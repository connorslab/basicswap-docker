ARG RUNTIME_IMAGE=ghcr.io/connorslab/basicswap-runtime:0.19.5-paperclip.26@sha256:46a7ea0df213be21ddb4a51d530380ea9a727cde5f23ac9c2fc18a5eacbc8866
FROM ${RUNTIME_IMAGE}
LABEL org.opencontainers.image.title="Paperclip BasicSwap for Docker"
USER root
COPY standalone/ /tmp/standalone/
RUN python /tmp/standalone/install.py && python -m compileall -q /opt/runtime && rm -r /tmp/standalone
USER 1000:1000
