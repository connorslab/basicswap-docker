ARG RUNTIME_IMAGE=ghcr.io/connorslab/basicswap-runtime:0.19.6-paperclip.34@sha256:a9166c4e75457220b7d89d8b37b9c7161c6cda2ada146334c5b8f45cfe5b7034
FROM ${RUNTIME_IMAGE}
LABEL org.opencontainers.image.title="Paperclip BasicSwap for Docker"
USER root
COPY standalone/ /tmp/standalone/
RUN python /tmp/standalone/install.py && python -m compileall -q /opt/runtime && rm -r /tmp/standalone
USER 1000:1000
