#!/usr/bin/env bash
set -euo pipefail

export KUBECONFIG=${KUBECONFIG:-/shared/kubeconfig}

echo "[cli] using KUBECONFIG=${KUBECONFIG}"
for _ in $(seq 1 30); do
    if kubectl get pod -l ray.io/cluster=raylab,ray.io/node-type=head 2>/dev/null \
            | grep -q ' Running '; then
        break
    fi
    sleep 2
done

PF_LOG=/tmp/raylab-pf.log
: > "${PF_LOG}"
echo "[cli] starting kubectl port-forward (10001=Ray Client, 8265=Dashboard)..."
nohup kubectl port-forward --address 0.0.0.0 \
        svc/raylab-head-svc 10001:10001 8265:8265 \
    >"${PF_LOG}" 2>&1 &
PF_PID=$!
echo "[cli] port-forward pid=${PF_PID}"

for _ in $(seq 1 60); do
    if (exec 3<>/dev/tcp/127.0.0.1/10001) 2>/dev/null; then
        exec 3>&- 3<&- 2>/dev/null || true
        echo "[cli] Ray Client port reachable on 127.0.0.1:10001"
        break
    fi
    sleep 1
done

tail -F "${PF_LOG}" &

exec jupyter lab \
    --ip=0.0.0.0 --port=8888 --no-browser --allow-root \
    --notebook-dir=/notebooks \
    --ServerApp.token='' --ServerApp.password='' \
    --ServerApp.disable_check_xsrf=True
