#!/usr/bin/env bash
set -euo pipefail

JAVA_HOME="${JAVA_HOME:-$HOME/.jdks/ms-21.0.10}"
export JAVA_HOME
ZK_HOME="${ZK_HOME:-$HOME/University/SR/lab_6/apache-zookeeper-3.8.4-bin}"
ZKSERVER="$ZK_HOME/bin/zkServer.sh"
CONF="$ZK_HOME/conf"

ports=(0 2181 2182 2183)

init_myid() {
    for i in 1 2 3; do
        d="/tmp/zookeeper/zk$i"
        mkdir -p "$d"
        echo "$i" > "$d/myid"
    done
}

cmd="${1:-status}"
case "$cmd" in
    start)
        init_myid
        for i in 1 2 3; do
            echo "== start serwera $i (zoo$i.cfg) =="
            "$ZKSERVER" --config "$CONF" start "zoo$i.cfg" || true
        done
        echo "Gotowe. Sprawdz: ./zk-ensemble.sh status"
        ;;
    stop)
        for i in 3 2 1; do
            echo "== stop serwera $i =="
            "$ZKSERVER" --config "$CONF" stop "zoo$i.cfg" || true
        done
        ;;
    status)
        for i in 1 2 3; do
            echo "== status serwera $i (port ${ports[$i]}) =="
            "$ZKSERVER" --config "$CONF" status "zoo$i.cfg" || true
        done
        ;;
    cli)
        n="${2:-1}"
        exec "$ZK_HOME/bin/zkCli.sh" -server "localhost:${ports[$n]}"
        ;;
    *)
        echo "Uzycie: $0 {start|stop|status|cli [n]}"
        exit 1
        ;;
esac
