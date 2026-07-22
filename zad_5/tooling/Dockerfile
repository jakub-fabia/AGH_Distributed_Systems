FROM rayproject/ray:2.55.1-py310

USER root

ARG KIND_VERSION=v0.27.0
ARG KUBECTL_VERSION=v1.34.4
ARG HELM_VERSION=v3.16.4
ARG DOCKER_CLI_VERSION=28.3.2

RUN apt-get update && apt-get install -y --no-install-recommends \
        ca-certificates curl bash jq procps net-tools iputils-ping dnsutils \
    && rm -rf /var/lib/apt/lists/*

RUN curl -fsSLo /usr/local/bin/kind \
        https://kind.sigs.k8s.io/dl/${KIND_VERSION}/kind-linux-amd64 \
    && chmod +x /usr/local/bin/kind

RUN curl -fsSLo /usr/local/bin/kubectl \
        https://dl.k8s.io/release/${KUBECTL_VERSION}/bin/linux/amd64/kubectl \
    && chmod +x /usr/local/bin/kubectl

RUN curl -fsSLo /tmp/helm.tgz \
        https://get.helm.sh/helm-${HELM_VERSION}-linux-amd64.tar.gz \
    && tar -xzf /tmp/helm.tgz -C /tmp \
    && mv /tmp/linux-amd64/helm /usr/local/bin/helm \
    && rm -rf /tmp/helm.tgz /tmp/linux-amd64

RUN curl -fsSLo /tmp/docker.tgz \
        https://download.docker.com/linux/static/stable/x86_64/docker-${DOCKER_CLI_VERSION}.tgz \
    && tar -xzf /tmp/docker.tgz -C /tmp \
    && mv /tmp/docker/docker /usr/local/bin/docker \
    && rm -rf /tmp/docker.tgz /tmp/docker

RUN pip install --no-cache-dir jupyterlab fastcdc ipywidgets

WORKDIR /work
