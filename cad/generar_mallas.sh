#!/bin/bash
# Regenera cad/stl/*.stl y meshes/*.dae. Necesita FreeCAD (variable FREECAD para otra ruta).
AQUI="$(cd "$(dirname "$0")" && pwd)"
FREECAD="${FREECAD:-$HOME/Applications/FreeCAD.AppImage}"
env -i HOME="$HOME" PATH=/usr/bin:/bin CARRITO_MESHES="$AQUI/stl" \
    "$FREECAD" freecadcmd "$AQUI/generar_mallas.py" 2>&1 \
    | tr '\t' '\n' | grep -aE 'caras|LISTO|rror'
python3 "$AQUI/colorear.py"
