"""The minimum supported host interpreter (not a claim of tested future versions)."""
import sys

MIN_PYTHON = (3, 13)
PYTHON_REQUIRED = "Agent Range requires Python 3.13 or newer; recreate the virtual environment with a supported interpreter."


def supported_python(version):
    return tuple(version[:2]) >= MIN_PYTHON


def require_python():
    if not supported_python(sys.version_info):
        raise RuntimeError(PYTHON_REQUIRED)
