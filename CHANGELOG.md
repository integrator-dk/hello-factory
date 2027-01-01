# Changelog

Each version is released as the image `hello-factory:<version>` in Factory's registry
(`acrfactoryweu2d99dd.azurecr.io/hello-factory`). The release pipeline (`.github/workflows/release.yml`) reads the
version from `metadata.version` in `factory.yaml`.

## 1.4.4

Image tag: `hello-factory:1.4.4`

- **Security (ISF-523):** rebuilds the image with the glibc security fix. `libc6` and `libc-bin` are now
  2.41-12+deb13u6 from trixie-security. This fixes the two fixable HIGH vulnerabilities that Factory's image scan
  found in 1.4.3 (finding 7aaff7aefb59ecf6). The finding closes when the next scan of the released image no longer sees them.
- The Dockerfile upgrades `libc6`/`libc-bin` explicitly. The build fails if an installed version is older than the
  fixed one (`dpkg --compare-versions`). The ISF-143 OpenSSL check is unchanged.
- The base image tag is unchanged: the newest `python:3.12-slim` still had glibc 2.41-12+deb13u5, so the fix is
  installed from trixie-security during the build. A unit test (`DockerfileSecurityFixTest`) fails CI if the
  explicit upgrade or the version check is removed or weakened.
- apt runs non-interactively during the build (`DEBIAN_FRONTEND=noninteractive`, build-time only).
