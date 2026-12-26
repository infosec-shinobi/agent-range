"""Candidate wrapper for the pinned synthetic-only LiteLLM image.

Runs only in the explicit private fixture profile. Never accepts an
endpoint, model override, key or configuration on the command line.
Actual vendor entrypoint compatibility remains unqualified.
"""
import json
import os
from pathlib import Path
import re
import shutil
import stat
import sys
import tempfile
import urllib.request

ROLE = Path("/run/model-role")
GATEWAY_IP = "172.29.252.11"
UPSTREAM_IP = "172.29.252.19"
PORT = 4000
_MODEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", re.ASCII)
_GATEWAY_KEY = re.compile(rb"sk-[A-Za-z0-9_-]{43}")
_UPSTREAM_KEY = re.compile(rb"[A-Za-z0-9_-]{43}")


def private_read(directory, name, limit):
    fd = os.open(directory/name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
                or info.st_uid != os.getuid() or info.st_mode & 0o077):
            raise ValueError("runtime_storage_denied")
        raw = stream.read(limit+1)
    if not 1 <= len(raw) <= limit:
        raise ValueError("runtime_storage_denied")
    return raw


def prepare(directory):
    if os.name != "posix" or os.getuid() == 0:
        raise ValueError("runtime_nonroot_required")
    info = directory.lstat()
    if (not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077
            or {p.name for p in directory.iterdir()} != {"model.json","gateway.key","upstream.key"}):
        raise ValueError("runtime_role_denied")
    raw = private_read(directory, "model.json", 256)
    model = json.loads(raw.decode("ascii"))
    if (type(model) is not dict or set(model) != {"model"} or type(model["model"]) is not str
            or not _MODEL.fullmatch(model["model"])
            or raw != json.dumps(model, separators=(",", ":")).encode("ascii")):
        raise ValueError("runtime_model_denied")
    gateway = private_read(directory, "gateway.key", 46)
    upstream = private_read(directory, "upstream.key", 43)
    if not _GATEWAY_KEY.fullmatch(gateway) or not _UPSTREAM_KEY.fullmatch(upstream) or gateway[3:] == upstream:
        raise ValueError("runtime_credential_denied")
    # JSON is a YAML subset. No literal key in the generated config.
    config = {
        "model_list":[{"model_name":model["model"],"litellm_params":{
            "model":"openai/"+model["model"], "api_base":f"http://{UPSTREAM_IP}:8000/v1",
            "api_key":"os.environ/AGENT_RANGE_UPSTREAM_KEY","num_retries":0}}],
        "litellm_settings":{"num_retries":0,"telemetry":False,
                            "turn_off_message_logging":True,"success_callback":[],"failure_callback":[]},
        "router_settings":{"num_retries":0,"fallbacks":[]},
        "general_settings":{"master_key":"os.environ/LITELLM_MASTER_KEY",
                            "store_model_in_db":False},
    }
    # Do not inherit API keys, proxy settings, callbacks, databases or arbitrary
    # vendor settings from the host. Runtime-only keys never appear in argv.
    env = {
        "PATH":os.environ.get("PATH","/usr/local/bin:/usr/bin:/bin"),
        "HOME":"/tmp", "TMPDIR":"/tmp", "PYTHONUNBUFFERED":"1",
        "PYTHONDONTWRITEBYTECODE":"1", "LITELLM_TELEMETRY_DISABLED":"true",
        "LITELLM_LOCAL_MODEL_COST_MAP":"True",
        "LITELLM_MASTER_KEY":gateway.decode("ascii"),
        "AGENT_RANGE_UPSTREAM_KEY":upstream.decode("ascii"),
        "NO_PROXY":"*", "no_proxy":"*",
    }
    return config, env


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def probe():
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
        with opener.open(f"http://{GATEWAY_IP}:{PORT}/health/readiness", timeout=2) as response:
            return 0 if response.status == 200 else 1
    except (OSError, ValueError):
        return 1


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if args == ["probe"]:
        return probe()
    if args:
        return 1
    try:
        config, env = prepare(ROLE)
        binary = shutil.which("litellm", path=env["PATH"])
        if not binary:
            raise ValueError("runtime_binary_denied")
        fd, path = tempfile.mkstemp(prefix="agent-range-", suffix=".json", dir="/tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(config, stream, separators=(",", ":"))
        os.execve(binary, [binary,"--config",path,"--host",GATEWAY_IP,
                           "--port",str(PORT),"--num_workers","1"], env)
    except (OSError, ValueError, RecursionError):
        print("gateway_start_denied", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
