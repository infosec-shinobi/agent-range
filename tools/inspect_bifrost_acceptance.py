"""H04.3d1: read-only, provider-specific Bifrost acceptance observations."""
import hashlib

from tools import inspect_model_acceptance as common
from tools import manage_model_deployment as d

PIN = d.ROOT / "infrastructure/model-gateway/bifrost.release.json"
PIN_SHA = "9affebd62d5876313bf3a2a7395e60acaf388c3971c824423a10feb12145bb18"
IMAGES = d.ROOT / "infrastructure/model-gateway/bifrost.acceptance-images.json"
IMAGES_SHA = "958baff868c3d8145811f668671e11f9cef78392d5f7a1f5319b98de30beab88"
require = common._require


def _checked_json(path, digest):
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == digest)
    return d._json(raw)


def _pins():
    release = _checked_json(PIN, PIN_SHA)
    images = _checked_json(IMAGES, IMAGES_SHA)
    require(images["bifrost"]["image"] == release["image"])
    for platform, metadata in images["bifrost"]["platforms"].items():
        require(all(metadata[k] == release["platforms"][platform][k]
                    for k in ("manifest_digest", "config_digest")))
    for role, recipe in (("bifrost", "gateway"), ("python", "runtime")):
        lines = (d.ROOT / f"services/bifrost-model-{recipe}/Dockerfile").read_text().splitlines()
        require([line for line in lines if line.startswith("FROM ")][-1]
                == "FROM " + images[role]["image"])
    return images


def _config_matches(observed, expected):
    # Registry OCI configs omit fields that Docker may represent as typed
    # empty values. No arbitrary falsy values or unexpected keys in maps.
    require(type(observed) is dict)
    for key, val in expected.items():
        actual = observed.get(key)
        if val is None:
            empty = {"User": "", "WorkingDir": "", "Entrypoint": [], "Cmd": [],
                     "ExposedPorts": {}, "Volumes": {}}[key]
            require(actual is None or (type(actual) is type(empty) and actual == empty))
        else:
            require(type(actual) is type(val) and actual == val)


def _base(engine, name, spec):
    item = common._image(engine, spec["image"])
    pin = spec["platforms"]["linux/" + item["Architecture"]]
    digest = spec["image"].split("@")[1]
    repos = (["docker.io/maximhq/bifrost", "maximhq/bifrost"] if name == "bifrost"
             else ["docker.io/library/python", "library/python", "python"])
    refs = item["RepoDigests"]
    require(type(refs) is list and any(repo + "@" + digest in refs for repo in repos)
            and item["Id"] == pin["config_digest"]
            and common._layers(item) == pin["diff_ids"])
    _config_matches(item["Config"], pin["config"])
    return item


def _bases(engine):
    pins = _pins()
    bases = {name: _base(engine, name, pins[name]) for name in ("bifrost", "python")}
    require(bases["bifrost"]["Architecture"] == bases["python"]["Architecture"])
    return bases, {"base_images": {name: {"id": image["Id"], "platform": "linux/" + image["Architecture"]}
                                   for name, image in bases.items()}}


def _runtime_images(engine, containers, bases):
    ids = {}
    for role, container in containers.items():
        gateway = role == "model-gateway"
        base = bases["bifrost" if gateway else "python"]
        iid = container["Image"]
        require(type(iid) is str and common.DIGEST.fullmatch(iid))
        image = common._image(engine, iid)
        require(image["Id"] == iid and image["Architecture"] == base["Architecture"])
        layers, derived = common._layers(base), common._layers(image)
        # Gateway recipe adds one COPY. Python recipe adds three filesystem
        # instructions plus a possible WORKDIR layer, depending on builder.
        extra = len(derived) - len(layers)
        require(derived[:len(layers)] == layers and extra in ((1,) if gateway else (3, 4)))
        entry = ["/agent-range-bifrost"] if gateway else [
            "python", "-m", "dashboard.backend.bifrost_model_runtime"]
        cmd = [] if gateway else [role.removeprefix("model-")]
        env = base["Config"]["Env"][:]
        if not gateway:
            env += ["PYTHONDONTWRITEBYTECODE=1", "PYTHONUNBUFFERED=1"]
        expected = {"Entrypoint": entry, "Cmd": None, "User": "65532:65532",
                    "WorkingDir": "/app", "Env": env,
                    "Volumes": {"/app/data": {}} if gateway else None,
                    "ExposedPorts": {"8080/tcp": {}} if gateway else None}
        _config_matches(image["Config"], expected)
        actual = container["Config"]
        _config_matches(actual, {"Entrypoint": entry, "Cmd": cmd or None, "Env": env,
                                 "WorkingDir": "/app", "Volumes": expected["Volumes"],
                                 "ExposedPorts": expected["ExposedPorts"]})
        ids[role] = iid
    return ids


def inspect(registry, engine_factory, phase, scope, generation):
    """Never accepts a LiteLLM registration or launches a workload."""
    return common._inspect(registry, engine_factory, phase, scope, generation,
                           provider="bifrost", profile="bifrost_synthetic_candidate",
                           bases=_bases, runtime_images=_runtime_images)


def main(argv=None):
    return common._main(inspect, __doc__, argv)


if __name__ == "__main__":
    raise SystemExit(main())
