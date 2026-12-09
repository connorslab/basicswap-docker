ARG RUNTIME_IMAGE=ghcr.io/connorslab/basicswap-runtime:0.19.5-paperclip.23@sha256:5b029f8f762879e0c7d71b24d0ed649287c8c752f2f057aab612b0c23e6e5c91
FROM ${RUNTIME_IMAGE}
LABEL org.opencontainers.image.title="Paperclip BasicSwap for Docker"
USER root
COPY standalone/ /tmp/standalone/
RUN python /tmp/standalone/install.py && python -m compileall -q /opt/runtime && rm -r /tmp/standalone
USER 1000:1000
