#!/usr/bin/env bash
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
JAVA_HOME="${JAVA_HOME:-$HOME/.jdks/ms-21.0.10}"
ZK_HOME="${ZK_HOME:-$HOME/University/SR/lab_6/apache-zookeeper-3.8.4-bin}"
ZK_CONNECT="${ZK_CONNECT:-localhost:2181,localhost:2182,localhost:2183}"

CP="$HERE/out:$ZK_HOME/lib/*"

if [ "$#" -eq 0 ]; then
    set -- xclock
fi

echo "Ensemble:   $ZK_CONNECT"
echo "Aplikacja:  $*"
exec "$JAVA_HOME/bin/java" -cp "$CP" ZnodeWatcherApp "$ZK_CONNECT" "$@"
