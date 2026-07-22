#!/usr/bin/env bash
set -euo pipefail

CLUSTER_NAME="${CLUSTER_NAME:-raylab}"
KIND_NET="${KIND_EXPERIMENTAL_DOCKER_NETWORK:-raylab-net}"
RAY_IMAGE="rayproject/ray:2.55.1-py310"
KUBERAY_VERSION="${KUBERAY_VERSION:-1.4.2}"

echo "[bootstrap] waiting for docker.sock..."
for _ in $(seq 1 30); do
    if docker info >/dev/null 2>&1; then
        break
    fi
    sleep 1
done
docker info >/dev/null

if kind get clusters 2>/dev/null | grep -qx "${CLUSTER_NAME}"; then
    echo "[bootstrap] kind cluster '${CLUSTER_NAME}' already exists, skipping create"
else
    echo "[bootstrap] creating kind cluster '${CLUSTER_NAME}' on network '${KIND_NET}'..."
    KIND_EXPERIMENTAL_DOCKER_NETWORK="${KIND_NET}" \
        kind create cluster --name "${CLUSTER_NAME}" --config /k8s/kind-config.yaml --wait 180s
fi

mkdir -p /shared
kind get kubeconfig --name "${CLUSTER_NAME}" --internal > /shared/kubeconfig
chmod a+r /shared/kubeconfig
export KUBECONFIG=/shared/kubeconfig

echo "[bootstrap] kubeconfig server:"
grep server: /shared/kubeconfig | head -1

echo "[bootstrap] waiting for kube-apiserver..."
for _ in $(seq 1 30); do
    if kubectl get nodes >/dev/null 2>&1; then
        break
    fi
    sleep 2
done
kubectl wait --for=condition=Ready nodes --all --timeout=180s
kubectl get nodes -o wide

if ! docker image inspect "${RAY_IMAGE}" >/dev/null 2>&1; then
    echo "[bootstrap] pulling ${RAY_IMAGE} on host docker..."
    docker pull "${RAY_IMAGE}"
fi
echo "[bootstrap] loading ${RAY_IMAGE} into kind nodes..."
docker save --platform linux/amd64 "${RAY_IMAGE}" -o /tmp/ray.tar
kind load image-archive /tmp/ray.tar --name "${CLUSTER_NAME}"
rm -f /tmp/ray.tar

if helm list -n default 2>/dev/null | awk '{print $1}' | grep -qx kuberay-operator; then
    echo "[bootstrap] KubeRay operator already installed"
else
    echo "[bootstrap] installing KubeRay operator ${KUBERAY_VERSION}..."
    helm repo add kuberay https://ray-project.github.io/kuberay-helm/ >/dev/null 2>&1 || true
    helm repo update >/dev/null
    helm install kuberay-operator kuberay/kuberay-operator \
        --version "${KUBERAY_VERSION}" --wait --timeout 5m
fi

echo "[bootstrap] applying RayCluster..."
kubectl apply -f /k8s/raycluster.yaml

echo "[bootstrap] waiting for Ray head pod..."
for _ in $(seq 1 60); do
    if kubectl get pod -l ray.io/cluster=raylab,ray.io/node-type=head 2>/dev/null \
            | grep -q ' Running '; then
        break
    fi
    sleep 5
done
kubectl wait --for=condition=Ready pod \
    -l ray.io/cluster=raylab,ray.io/node-type=head --timeout=300s

echo "[bootstrap] waiting for Ray worker pods..."
kubectl wait --for=condition=Ready pod \
    -l ray.io/cluster=raylab,ray.io/node-type=worker --timeout=300s || true

echo ""
kubectl get pods -o wide
echo ""
echo "[bootstrap] Ray cluster ready."
