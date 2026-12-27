FROM python:3.11-slim-trixie AS base
ENV PYTHONUNBUFFERED=1
RUN apt-get update && apt-get upgrade -y && rm -rf /var/lib/apt/lists/*

FROM base AS builder
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential git libxml2-dev libxslt1-dev && rm -rf /var/lib/apt/lists/*
ENV VIRTUAL_ENV=/opt/venv
ENV PATH="/opt/venv/bin:${PATH}"
RUN python -m venv /opt/venv
COPY requirements.txt requirements-opac-ssm.txt /app/
RUN pip --no-cache-dir install --upgrade pip setuptools wheel
RUN pip --no-cache-dir install --src /src -r /app/requirements.txt
RUN pip --no-cache-dir install --src /src --no-deps -r /app/requirements-opac-ssm.txt
RUN python -c "from opac_ssm_api import utils; utils.generate_pb_files(host='raw.githubusercontent.com', port='80', proto_path='/scieloorg/opac_ssm/master/grpc_ssm/opac.proto')" \
    && sed -i 's/^import opac_pb2/from opac_ssm_api import opac_pb2/' \
       /src/opac-ssm-api/opac_ssm_api/opac_pb2_grpc.py

COPY docker/patch-runtime.py /tmp/patch-runtime.py
RUN python /tmp/patch-runtime.py && python -m pip uninstall -y pip

# Use the interpreter from the minimal Debian runtime at its installed path.
RUN ln -sfn /usr/bin/python3.11 /opt/venv/bin/python \
    && sed -i "s|/usr/local/bin|/usr/bin|g" /opt/venv/pyvenv.cfg

FROM dhi.io/python:3.11-debian13 AS runtime-base
FROM base AS runtime-packages
COPY --from=runtime-base / /runtime/
COPY docker/prepare-runtime.sh /tmp/prepare-runtime.sh
RUN sh /tmp/prepare-runtime.sh

FROM scratch
COPY --from=runtime-packages /runtime/ /
ENV PYTHONUNBUFFERED=1
ENTRYPOINT []

ENV PATH="/opt/venv/bin:${PATH}"
# Build-time metadata as defined at http://label-schema.org
ARG OPAC_PROC_BUILD_DATE
ARG OPAC_PROC_VCS_REF
ARG OPAC_PROC_WEBAPP_VERSION

ENV OPAC_PROC_BUILD_DATE=${OPAC_PROC_BUILD_DATE}
ENV OPAC_PROC_VCS_REF=${OPAC_PROC_VCS_REF}
ENV OPAC_PROC_WEBAPP_VERSION=${OPAC_PROC_WEBAPP_VERSION}

LABEL org.label-schema.build-date=$OPAC_PROC_BUILD_DATE \
      org.label-schema.name="OPAC Proc - development build" \
      org.label-schema.description="OPAC Proc main app" \
      org.label-schema.url="https://github.com/scieloorg/opac_proc/" \
      org.label-schema.vcs-ref=$OPAC_PROC_VCS_REF \
      org.label-schema.vcs-url="https://github.com/scieloorg/opac_proc/" \
      org.label-schema.vendor="SciELO" \
      org.label-schema.version=$OPAC_PROC_WEBAPP_VERSION \
      org.label-schema.schema-version="1.0"

COPY --from=builder /src /src
COPY --from=builder /opt/venv /opt/venv

COPY --chmod=0555 docker/start-rq.py /start_worker.sh
COPY --chmod=0555 docker/start-rq.py /start_scheduler.sh

COPY --chown=65534:65534 opac_proc/ /app/opac_proc/
COPY --chown=65534:65534 VERSION /app/VERSION
USER 65534:65534

EXPOSE 8000
WORKDIR /app

CMD ["gunicorn", "-k", "gevent", "--workers", "3", "--bind", "0.0.0.0:8000", "opac_proc.web.webapp:app", "--log-level", "INFO"]
