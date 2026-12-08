ARG RUNTIME_IMAGE=ghcr.io/connorslab/basicswap-runtime:0.19.5-paperclip.15@sha256:531122feb73e5dfc9c4e9204f2f00608965db1e150bebe1f1aa40c014244da4a
FROM ${RUNTIME_IMAGE}
LABEL org.opencontainers.image.title="Paperclip BasicSwap for Docker"
USER root
COPY standalone/ /tmp/standalone/
RUN python /tmp/standalone/install.py && python -m compileall -q /opt/runtime && rm -r /tmp/standalone
USER 1000:1000
