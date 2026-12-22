ARG RUNTIME_IMAGE=ghcr.io/connorslab/basicswap-runtime:0.19.7-paperclip.37@sha256:50976b4ba86014b7112cbf4620789f2a5fcde2aeb71fff12c9378d027be3d4f4
FROM ${RUNTIME_IMAGE}
LABEL org.opencontainers.image.title="Paperclip BasicSwap for Docker"
USER root
COPY standalone/ /tmp/standalone/
RUN python /tmp/standalone/install.py && python -m compileall -q /opt/runtime && rm -r /tmp/standalone
USER 1000:1000
