ARG RUNTIME_IMAGE=ghcr.io/connorslab/basicswap-runtime:0.19.7-paperclip.38@sha256:0c06852b68c089484b3e957535cfe734dacd96225512de8a7c5108e2e14e24a8
FROM ${RUNTIME_IMAGE}
LABEL org.opencontainers.image.title="Paperclip BasicSwap for Docker"
USER root
COPY standalone/ /tmp/standalone/
RUN python /tmp/standalone/install.py && python -m compileall -q /opt/runtime && rm -r /tmp/standalone
USER 1000:1000
