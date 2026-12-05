FROM python:3.15-slim
# Pull in Debian security fixes newer than the base image (Factory image scan, standards/security).
# ISF-143: upgrade the OpenSSL packages explicitly, so the fix doesn't depend only on the general upgrade.
RUN apt-get update \
    && apt-get upgrade -y --no-install-recommends \
    && apt-get install -y --only-upgrade --no-install-recommends libssl3t64 openssl openssl-provider-legacy \
    && rm -rf /var/lib/apt/lists/*
# Fail the build if the OpenSSL fix is missing (ISF-143: libssl3t64/openssl/openssl-provider-legacy, fixed in 3.5.10-1~deb13u1).
# Each package must be installed ("ii") and at least that version; a missing or misspelled package fails too.
# A minimum version, not an exact pin: Debian's security archive keeps only the newest build, so a pin would break later builds.
RUN min=3.5.10-1~deb13u1; \
    for p in libssl3t64 openssl openssl-provider-legacy; do \
      case "$(dpkg-query -W -f='${db:Status-Abbrev}' "$p" 2>/dev/null)" in \
        ii*) ;; \
        *) echo "$p is not installed; expected >= $min" >&2; exit 1 ;; \
      esac; \
      v="$(dpkg-query -W -f='${Version}' "$p")"; \
      dpkg --compare-versions "$v" ge "$min" || { echo "$p $v is older than $min" >&2; exit 1; }; \
      echo "$p $v ok"; \
    done
ARG VERSION=dev
LABEL org.opencontainers.image.version=$VERSION
LABEL org.opencontainers.image.source=https://github.com/integrator-dk/hello-factory
# PREFECT_HOME must be writable for the non-root user that runs jobs (standards/jobs).
ENV PYTHONUNBUFFERED=1 PREFECT_HOME=/tmp/prefect
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py .
COPY static/ static/
COPY flows/ flows/
USER 10001
EXPOSE 8080
CMD ["python", "app.py"]
