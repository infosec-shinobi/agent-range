# Candidate only; no supported Compose launch or live qualification.
FROM python:3.14-slim-bookworm@sha256:4d84f2ac464feeb211ba2fdc3e8766446938404b01ab71b16171404119d20b85
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY services/model-runtime/requirements-lock.txt ./requirements-lock.txt
RUN pip install --no-cache-dir --no-deps -r requirements-lock.txt && pip check
COPY dashboard/backend/model_gateway_contract.py dashboard/backend/model_provider.py dashboard/backend/model_approval.py dashboard/backend/model_profile.py dashboard/backend/model_http_ingress.py dashboard/backend/synthetic_model_upstream.py dashboard/backend/model_runtime.py dashboard/backend/bifrost_model_route.py dashboard/backend/bifrost_model_http.py dashboard/backend/bifrost_model_profile.py dashboard/backend/bifrost_model_runtime.py ./dashboard/backend/
USER 65532:65532
ENTRYPOINT ["python","-m","dashboard.backend.bifrost_model_runtime"]
