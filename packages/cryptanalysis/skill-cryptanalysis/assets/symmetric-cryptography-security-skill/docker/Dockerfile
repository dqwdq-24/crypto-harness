ARG BASE_IMAGE
FROM ${BASE_IMAGE}

ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates build-essential clang cmake ninja-build make git python3 python3-pip \
    openssl libssl-dev valgrind pkg-config jq file gdb afl++ \
    sagemath python3-z3 python3-pycryptodome \
    && rm -rf /var/lib/apt/lists/*
RUN python3 -m pip install --no-cache-dir --break-system-packages \
    pytest hypothesis cryptography crypto-condor
WORKDIR /case

# Build with a digest-pinned image in the assessment record, for example:
# docker build --build-arg BASE_IMAGE=kali-rolling@sha256:<digest> ...
