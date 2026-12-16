FROM ghcr.io/spiffe/spire-server:1.11.2 AS spire
FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64

RUN install -d -m 0700 -o 1000 -g 1000 /run/spire/bootstrap
COPY --from=spire /opt/spire/bin/spire-server /opt/spire/bin/spire-server
COPY bootstrap.py agent.conf /opt/spire/bootstrap/
USER 1000:1000
ENTRYPOINT ["python", "/opt/spire/bootstrap/bootstrap.py"]
