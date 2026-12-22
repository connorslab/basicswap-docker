ARG RUNTIME_IMAGE=ghcr.io/connorslab/basicswap-runtime:0.19.7-paperclip.39@sha256:c89b0dc61d6da1f71685129b90d1e490b40b70549bbc6b593100401e0bfc461d
FROM ${RUNTIME_IMAGE}
LABEL org.opencontainers.image.title="Paperclip BasicSwap for Docker"
USER root
COPY standalone/ /tmp/standalone/
RUN python /tmp/standalone/install.py && python -m compileall -q /opt/runtime && rm -r /tmp/standalone
USER 1000:1000
