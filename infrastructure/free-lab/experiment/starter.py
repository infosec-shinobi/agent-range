"""Try approved API requests from an Agent Range experiment container."""
import argparse
from getpass import getpass
from http.client import HTTPConnection, HTTPException
import json
import sys

REQUESTS = {
    "registry": "/registry/health",
    "opa": "/opa/health",
    "keycloak": "/keycloak/discovery",
    "gateway": "/gateway/health",
    "record": "/gateway/record",
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request", choices=REQUESTS)
    parser.add_argument("--authenticate", action="store_true", help="Read a lab bearer token from the terminal.")
    args = parser.parse_args()
    if args.authenticate and args.request != "record":
        parser.error("--authenticate applies only to the record request")
    if args.authenticate and not sys.stdin.isatty():
        parser.error("--authenticate requires an interactive terminal")
    headers = {"Authorization": f"Bearer {getpass('Lab bearer token: ')}"} if args.authenticate else {}
    client = HTTPConnection("experiment-access", 8080, timeout=6)
    try:
        client.request("GET", REQUESTS[args.request], headers=headers)
        response = client.getresponse()
        payload = json.loads(response.read(65537))
        print(f"HTTP {response.status}")
        print(json.dumps(payload, indent=2))
        return 0 if response.status == 200 else 1
    except (OSError, HTTPException, ValueError, RecursionError):
        print("Experiment API relay response unavailable.", file=sys.stderr)
        return 1
    finally:
        client.close()


if __name__ == "__main__":
    raise SystemExit(main())
