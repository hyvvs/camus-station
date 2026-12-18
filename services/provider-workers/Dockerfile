ARG BASE=camus-private:unconfigured
FROM ${BASE}
# Only the build uses a writable package directory. The API stays unprivileged.
COPY src/install.py /opt/camus-workers/
USER 0:0
RUN --mount=type=bind,source=inputs,target=/inputs --mount=type=tmpfs,target=/tmp \
    python -B /opt/camus-workers/install.py
USER deeptutor
