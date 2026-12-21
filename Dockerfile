ARG RUNTIME_IMAGE=ghcr.io/connorslab/basicswap-runtime:0.19.7-paperclip.36@sha256:ef18b4c4b0fb5692474efc91ea1335d29f8393c2fec62911867889a2a4e6023c
FROM ${RUNTIME_IMAGE}
LABEL org.opencontainers.image.title="Paperclip BasicSwap for Docker"
USER root
COPY standalone/ /tmp/standalone/
RUN python /tmp/standalone/install.py && python -m compileall -q /opt/runtime && rm -r /tmp/standalone
USER 1000:1000
