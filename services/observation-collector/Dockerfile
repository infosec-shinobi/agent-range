FROM python:3.14-slim-bookworm@sha256:4d84f2ac464feeb211ba2fdc3e8766446938404b01ab71b16171404119d20b85
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY services/observation-collector/requirements-lock.txt ./requirements-lock.txt
RUN pip install --no-cache-dir --no-deps -r requirements-lock.txt && pip check
COPY dashboard/backend/service_observation.py dashboard/backend/observation_collector.py ./dashboard/backend/
USER 65532:65532
CMD ["python","-m","dashboard.backend.observation_collector"]
