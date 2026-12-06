# Pre-built Ubuntu 24.04 toolchain image for Dewdrop CI jobs.
# Published to ghcr.io/<owner>/<repo>/ci-ubuntu via .github/workflows/ci-image.yml.
FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive
ENV MISE_CONFIG_DIR=/etc/mise
ENV MISE_DATA_DIR=/opt/mise
ENV MISE_CACHE_DIR=/tmp/mise-cache
ENV DEW_WASI_SOCKETS_ADAPTER=/opt/dew-tools/wasi-adapter.wasm
ENV PATH="/opt/mise/shims:/opt/dew-tools/binaryen-version_134.a/bin:/opt/dew-tools/qemu-user/usr/bin:/opt/dew-venv/bin:${PATH}"

RUN apt-get update && apt-get install -y --no-install-recommends \
      binutils \
      ca-certificates \
      cargo \
      clang \
      curl \
      gcc \
      git \
      libssl-dev \
      lld \
      llvm \
      nodejs \
      python3 \
      python3-pip \
      python3-venv \
      rustc \
      strace \
      wabt \
      xz-utils \
    && rm -rf /var/lib/apt/lists/*

COPY requirements-check.txt /opt/dew-tools/requirements-check.txt
RUN python3 -m venv /opt/dew-venv \
    && /opt/dew-venv/bin/python -m pip install --no-cache-dir -r /opt/dew-tools/requirements-check.txt

RUN set -eux; \
    mkdir -p /opt/dew-tools; \
    qemu_package=qemu-user_10.2.1+ds-1ubuntu3_amd64.deb; \
    curl --fail --location --retry 3 --output "/tmp/$qemu_package" \
      "https://archive.ubuntu.com/ubuntu/pool/universe/q/qemu/$qemu_package"; \
    printf '%s  %s\n' 'e6bdaac070232a44b8657cad84ac0853d84b7167b55af82370af040291f55bd8' "/tmp/$qemu_package" | sha256sum --check; \
    dpkg-deb --extract "/tmp/$qemu_package" /opt/dew-tools/qemu-user; \
    rm -f "/tmp/$qemu_package"; \
    archive=binaryen-version_134.a-x86_64-linux.tar.gz; \
    curl --fail --location --retry 3 --output "/tmp/$archive" \
      "https://github.com/WebAssembly/binaryen/releases/download/version_134.a/$archive"; \
    printf '%s  %s\n' '1d36402f83ccef82f7d53ed5cc4a1f55b73b4e9e141e469397cdcdc33d46f6dd' "/tmp/$archive" | sha256sum --check; \
    tar -xf "/tmp/$archive" -C /opt/dew-tools; \
    rm -f "/tmp/$archive"; \
    curl --fail --location --retry 3 --output /opt/dew-tools/wasi-adapter.wasm \
      "https://github.com/bytecodealliance/wasmtime/releases/download/v51.0.1/wasi_snapshot_preview1.command.wasm"; \
    printf '%s  %s\n' '44be20650d407ff6c42c07b14bb20d0c25e97208a44badd0e00a7e87ff6575f5' /opt/dew-tools/wasi-adapter.wasm | sha256sum --check

COPY .mise.toml /etc/mise/config.toml
RUN --mount=type=secret,id=github_token \
    set -eux; \
    if [ -f /run/secrets/github_token ]; then export GITHUB_TOKEN="$(cat /run/secrets/github_token)"; fi; \
    curl --fail --location --retry 3 https://mise.run | MISE_INSTALL_PATH=/usr/local/bin/mise sh; \
    mise trust /etc/mise/config.toml; \
    mise install; \
    mise reshim; \
    rm -rf /tmp/mise-cache
