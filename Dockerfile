ARG RUNTIME_IMAGE=ghcr.io/connorslab/basicswap-runtime:0.19.6-paperclip.35@sha256:9ad904295ebead0adfd345a513ff8f5698fdaa80db325756635f8242c13544e2
FROM ${RUNTIME_IMAGE}
LABEL org.opencontainers.image.title="Paperclip BasicSwap for Docker"
USER root
COPY standalone/ /tmp/standalone/
RUN python /tmp/standalone/install.py && python -m compileall -q /opt/runtime && rm -r /tmp/standalone
USER 1000:1000
