#!/bin/bash
# Compila el paquete en un entorno limpio (solo ROS Humble), para no depender de
# otros workspaces que esten cargados en .bashrc.
REPO="$(dirname "$(readlink -f "$0")")"
# Dentro de un workspace (ws/src/repo) se usa ese workspace; si no, uno propio en ./ws
if [ "$(basename "$(dirname "$REPO")")" = src ]; then WS="$(dirname "$(dirname "$REPO")")"; else WS="$REPO/ws"; fi
mkdir -p "$WS" && cd "$WS" || exit 1
env -i HOME="$HOME" USER="$USER" LANG="$LANG" PATH=/usr/local/bin:/usr/bin:/bin REPO="$REPO" \
    bash --noprofile --norc -c '
        source /opt/ros/humble/setup.bash
        colcon build --symlink-install --base-paths "$REPO" --packages-select carrito "$@"' _ "$@"
