FROM python:3.14-slim-bookworm@sha256:4d84f2ac464feeb211ba2fdc3e8766446938404b01ab71b16171404119d20b85
WORKDIR /app
COPY services/control-api/requirements.txt services/control-api/requirements-lock.txt ./
RUN pip install --no-cache-dir -r requirements-lock.txt -r requirements.txt && pip check
COPY services/control-api/app.py .
COPY agent_range_gateway.py .
# Educational lab: run as root to initialize the named SQLite volume.
# Production deployments must use a provisioned writable directory and non-root UID.
EXPOSE 8000
CMD ["uvicorn","app:app","--host","0.0.0.0","--port","8000"]
