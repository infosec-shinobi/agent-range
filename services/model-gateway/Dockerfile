# The exact signature-reviewed H04.2a release. Build/runtime pending H04.2d.
FROM ghcr.io/berriai/litellm:v1.115.1@sha256:77a5829661ef3bcf03ba661ce9e59668ceaab6e1d1dc6dc52b14811209c43110
COPY services/model-gateway/entrypoint.py /app/agent-range-entrypoint.py
USER 65532:65532
ENTRYPOINT ["python","/app/agent-range-entrypoint.py"]
CMD []
