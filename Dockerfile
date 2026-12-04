FROM python:3.12-slim
# Pull in Debian security fixes newer than the base image (Factory image scan, standards/security).
RUN apt-get update && apt-get upgrade -y --no-install-recommends && rm -rf /var/lib/apt/lists/*
# Fail the build if the OpenSSL fix is missing (ISF-143: libssl3t64/openssl/openssl-provider-legacy, fixed in 3.5.10-1~deb13u1).
RUN for p in libssl3t64 openssl openssl-provider-legacy; do \
      v="$(dpkg-query -W -f='${Version}' "$p" 2>/dev/null)" || continue; \
      dpkg --compare-versions "$v" ge 3.5.10-1~deb13u1 || { echo "$p $v is older than 3.5.10-1~deb13u1" >&2; exit 1; }; \
    done
ARG VERSION=dev
LABEL org.opencontainers.image.source=https://github.com/integrator-dk/hello-factory
# PREFECT_HOME must be writable for the non-root user that runs jobs (standards/jobs).
ENV APP_VERSION=$VERSION PYTHONUNBUFFERED=1 PREFECT_HOME=/tmp/prefect
WORKDIR /app
RUN pip install --no-cache-dir "prefect==3.9.5"
COPY app.py .
COPY flows/ flows/
USER 10001
EXPOSE 8080
CMD ["python", "app.py"]
