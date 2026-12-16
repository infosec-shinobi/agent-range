"""Prepare one lab agent through the project-scoped SPIRE Server API socket."""
import json
from pathlib import Path
import subprocess
import tempfile
from uuid import UUID

SERVER = "/opt/spire/bin/spire-server"
SOCKET = "/run/spire/server/private/api.sock"
DIRECTORY = Path("/run/spire/bootstrap")
TEMPLATE = Path("/opt/spire/bootstrap/agent.conf")
TOKEN_MARKER = "# LAB_JOIN_TOKEN"


def server_command(*args: str) -> bytes:
    return subprocess.run(
        [SERVER, *args, "-socketPath", SOCKET], stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=True, timeout=10,
    ).stdout


def write_private(path: Path, contents: bytes) -> None:
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as file:
        temporary = Path(file.name)
        try:
            file.write(contents)
            file.close()
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


def bootstrap(directory: Path, template: str) -> None:
    if template.count(TOKEN_MARKER) != 1:
        raise ValueError("Invalid agent template")
    bundle = server_command("bundle", "show", "-format", "pem")
    if not bundle.startswith(b"-----BEGIN CERTIFICATE-----"):
        raise ValueError("Missing server trust bundle")
    agents = json.loads(server_command("agent", "list", "-attestationType", "join_token", "-output", "json"))["agents"]
    if not isinstance(agents, list):
        raise ValueError("Invalid agent inventory")
    token_config = ""
    if not agents:
        issued = json.loads(server_command("token", "generate", "-ttl", "120", "-output", "json"))
        token = str(UUID(issued["value"]))
        token_config = f'join_token = "{token}"'
    write_private(directory / "bundle.pem", bundle)
    write_private(directory / "agent.conf", template.replace(TOKEN_MARKER, token_config).encode("utf-8"))


if __name__ == "__main__":
    try:
        bootstrap(DIRECTORY, TEMPLATE.read_text(encoding="utf-8"))
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError, AttributeError, RecursionError):
        raise SystemExit("SPIRE bootstrap could not prepare the agent. Check the server and Compose service status.") from None
    print("SPIRE bootstrap prepared the agent configuration.")
