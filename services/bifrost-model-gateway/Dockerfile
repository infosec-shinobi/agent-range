# Isolated candidate only. The builder pin is from the reviewed Bifrost
# v2.9.2 source Dockerfile; compile a static stdlib-only Linux launcher.
FROM golang:1.27.4-alpine3.24@sha256:70bd7ddea8b6cbe5d6943cde279d6b67feb10cc924fb9100d1d8757c1575b280 AS launcher
WORKDIR /src
COPY services/bifrost-model-gateway/main.go services/bifrost-model-gateway/config.template.json ./
RUN --network=none CGO_ENABLED=0 GO111MODULE=off GOPROXY=off GOSUMDB=off GOTOOLCHAIN=local go build -trimpath -o /agent-range-bifrost main.go

# Preserve the pinned vendor Alpine/CGO runtime and native dependencies.
FROM docker.io/maximhq/bifrost:v2.9.2@sha256:1d0a243bf1d1c3e52c4673e0b8a0fca937774c3172e46023d1b5865cde76352e
COPY --from=launcher --chown=0:0 --chmod=0555 /agent-range-bifrost /agent-range-bifrost
USER 65532:65532
ENTRYPOINT ["/agent-range-bifrost"]
CMD []
