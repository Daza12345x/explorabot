#!/bin/bash
# Pruebas de la logica (fronteras y estaciones). No necesita Gazebo ni ROS.
cd "$(dirname "$(readlink -f "$0")")" || exit 1
# Sin plugins: el de ROS (launch_testing) no es compatible con el pytest instalado
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONPATH="$PWD" PYTHONDONTWRITEBYTECODE=1 \
    timeout 120 python3 -m pytest -q -p no:cacheprovider test "$@"
