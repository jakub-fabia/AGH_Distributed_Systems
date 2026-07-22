#!/usr/bin/env bash
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
JAVA_HOME="${JAVA_HOME:-$HOME/.jdks/ms-21.0.10}"
ZK_HOME="${ZK_HOME:-$HOME/University/SR/lab_6/apache-zookeeper-3.8.4-bin}"

CP="$ZK_HOME/lib/*"
mkdir -p "$HERE/out"

echo "JDK:        $JAVA_HOME"
echo "ZooKeeper:  $ZK_HOME"
"$JAVA_HOME/bin/javac" -cp "$CP" -d "$HERE/out" "$HERE/src/ZnodeWatcherApp.java"
echo "OK -> $HERE/out"
