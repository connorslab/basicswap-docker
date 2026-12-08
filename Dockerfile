ARG RUNTIME_IMAGE=ghcr.io/connorslab/basicswap-runtime:0.19.5-paperclip.13@sha256:35c351e6414dedcc17afe6b81ceab479e4eda9030318e62c3252fcee4f296b46
FROM ${RUNTIME_IMAGE}
LABEL org.opencontainers.image.title="Paperclip BasicSwap for Docker"
USER root
COPY standalone/ /tmp/standalone/
RUN python /tmp/standalone/install.py && python -m compileall -q /opt/runtime && rm -r /tmp/standalone
USER 1000:1000
