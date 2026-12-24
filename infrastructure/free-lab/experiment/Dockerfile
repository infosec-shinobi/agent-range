FROM python:3.14-slim-bookworm@sha256:4d84f2ac464feeb211ba2fdc3e8766446938404b01ab71b16171404119d20b85

ENV HOME=/workspace PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN mkdir -m 0700 /workspace && chown 10001:10001 /workspace
COPY --chown=10001:10001 workspace.txt /workspace/README.txt
COPY access.py starter.py /opt/agent-range/
USER 10001:10001
WORKDIR /workspace
CMD ["sleep", "infinity"]
