FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64

ENV HOME=/workspace PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN mkdir -m 0700 /workspace && chown 10001:10001 /workspace
COPY --chown=10001:10001 workspace.txt /workspace/README.txt
COPY access.py starter.py /opt/agent-range/
USER 10001:10001
WORKDIR /workspace
CMD ["sleep", "infinity"]
