ARG RUNTIME_IMAGE=ghcr.io/connorslab/basicswap-runtime:0.19.6-paperclip.33@sha256:00783a472298818fa2d00ce6b1c939892f9f0fdbbb4d117be5e98545f61e45a3
FROM ${RUNTIME_IMAGE}
LABEL org.opencontainers.image.title="Paperclip BasicSwap for Docker"
USER root
COPY standalone/ /tmp/standalone/
RUN python /tmp/standalone/install.py && python -m compileall -q /opt/runtime && rm -r /tmp/standalone
USER 1000:1000
