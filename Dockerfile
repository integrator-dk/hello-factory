# The base tag is deliberately unchanged for ISF-523: when it was fixed (2026-12-10), the newest python:3.12-slim
# (sha256:5b5fe805...) still shipped glibc 2.41-12+deb13u5, so no patched base image existed to move to. The fix comes
# from trixie-security below, and the version check fails the build if it is ever missing. Base bumps come from Dependabot.
FROM python:3.12-slim
# apt must never prompt during the build. ARG, not ENV: it applies to the build only and doesn't reach the runtime.
ARG DEBIAN_FRONTEND=noninteractive
# Pull in Debian security fixes newer than the base image (Factory image scan, standards/security).
# Upgrade the packages with known fixes explicitly, so a fix doesn't depend only on the general upgrade:
# ISF-143 OpenSSL (libssl3t64, openssl, openssl-provider-legacy), ISF-523 glibc (libc6, libc-bin).
RUN apt-get update \
    && apt-get upgrade -y --no-install-recommends \
    && apt-get install -y --only-upgrade --no-install-recommends \
       libssl3t64 openssl openssl-provider-legacy libc6 libc-bin \
    && rm -rf /var/lib/apt/lists/*
# Fail the build if a security fix is missing. Each entry is package=minimum version:
# ISF-143: OpenSSL fixed in 3.5.10-1~deb13u1. ISF-523: glibc fixed in 2.41-12+deb13u6.
# Each package must be installed ("ii") and at least that version; a missing or misspelled package fails too.
# A minimum version, not an exact pin: Debian's security archive keeps only the newest build, so a pin would break later builds.
RUN for req in \
      libssl3t64=3.5.10-1~deb13u1 openssl=3.5.10-1~deb13u1 openssl-provider-legacy=3.5.10-1~deb13u1 \
      libc6=2.41-12+deb13u6 libc-bin=2.41-12+deb13u6; do \
      p="${req%%=*}"; min="${req#*=}"; \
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
