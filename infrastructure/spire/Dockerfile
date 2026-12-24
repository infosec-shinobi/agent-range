FROM ghcr.io/spiffe/spire-server:1.11.2 AS spire
FROM python:3.14-slim-bookworm@sha256:4d84f2ac464feeb211ba2fdc3e8766446938404b01ab71b16171404119d20b85

RUN install -d -m 0700 -o 1000 -g 1000 /run/spire/bootstrap
COPY --from=spire /opt/spire/bin/spire-server /opt/spire/bin/spire-server
COPY bootstrap.py agent.conf /opt/spire/bootstrap/
USER 1000:1000
ENTRYPOINT ["python", "/opt/spire/bootstrap/bootstrap.py"]
