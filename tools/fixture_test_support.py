"""Real loopback transport fault helpers for native fixture regressions only."""
from contextlib import contextmanager
import socket


@contextmanager
def unavailable_endpoint():
    """Reserve an ephemeral TCP endpoint without listening or serving HTTP.

    Keeping the socket bound prevents the gateway's ephemeral listener from
    accidentally reusing the fault endpoint. Windows SO_REUSEADDR permits
    overlapping binds; explicitly request exclusive ownership there.
    """
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        sock.bind(("127.0.0.1", 0))
        yield f"http://127.0.0.1:{sock.getsockname()[1]}"
