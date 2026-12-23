#!/bin/bash
# Arranca y maneja el carrito explorador.  ./carrito.sh ayuda
REPO="$(dirname "$(readlink -f "$0")")"
# Dentro de un workspace (ws/src/repo) se usa ese workspace; si no, uno propio en ./ws
if [ "$(basename "$(dirname "$REPO")")" = src ]; then WS="$(dirname "$(dirname "$REPO")")"; else WS="$REPO/ws"; fi

ayuda() {
    cat <<'T'
Uso: ./carrito.sh <orden>

  explorar [mundo]            Demo completa: explora, hace el mapa y patrulla.
                              mundo: almacen (por defecto) o laboratorio
  patrullar [carpeta]         Patrulla sobre un mapa ya guardado (por defecto, el último)

Con el carrito ya andando, desde otra terminal:
  ir <estación>               Va a una estación, por ejemplo: ./carrito.sh ir E3
  pausar | seguir             Detiene o continúa la exploración
  ronda | parar               Empieza otra patrulla, o la detiene
  estado                      Qué está haciendo

Opciones extra de explorar y patrullar, al final:
  gui:=false                  Sin la ventana de Gazebo (más ligero)
  rviz:=false                 Sin RViz
  estaciones:=8               Cuántas estaciones crear (solo explorar)

Para terminar: Ctrl+C en la terminal donde lo arrancaste.
T
}

# Entorno limpio: otros workspaces cargados en .bashrc no deben mezclarse aqui
if [ -z "$CARRITO_LIMPIO" ]; then
    guardar=()
    for v in HOME USER LANG TERM DISPLAY XAUTHORITY WAYLAND_DISPLAY XDG_RUNTIME_DIR XDG_SESSION_TYPE \
             DBUS_SESSION_BUS_ADDRESS ROS_DOMAIN_ID GAZEBO_MASTER_URI; do
        [ -n "${!v}" ] && guardar+=("$v=${!v}")
    done
    exec env -i "${guardar[@]}" PATH=/usr/local/bin:/usr/bin:/bin CARRITO_LIMPIO=1 \
        bash --noprofile --norc "$REPO/$(basename "$0")" "$@"
fi

orden="${1:-ayuda}"
[ $# -gt 0 ] && shift

preparar() {
    if [ ! -f /opt/ros/humble/setup.bash ]; then
        echo "Hace falta ROS 2 Humble en /opt/ros/humble."; exit 1
    fi
    if [ ! -f "$WS/install/setup.bash" ]; then
        echo "Primera vez: compilando..."
        "$REPO/compilar.sh" || exit 1
    fi
    source /opt/ros/humble/setup.bash
    source /usr/share/gazebo/setup.sh
    source "$WS/install/local_setup.bash"
}

revisar_libre() {
    local otros
    otros="$(pgrep -x gzserver | tr '\n' ' ')"
    if [ -n "$otros" ]; then
        echo "Ya hay una simulación de Gazebo abierta (proceso $otros)."
        echo "No la cierro por ti. Ciérrala con Ctrl+C en su terminal y vuelve a intentar."
        exit 1
    fi
}

grafica() {
    # La NVIDIA solo si su driver responde; si no, la grafica integrada
    if nvidia-smi >/dev/null 2>&1; then
        export __NV_PRIME_RENDER_OFFLOAD=1 __GLX_VENDOR_LIBRARY_NAME=nvidia
        echo "Gráfica: NVIDIA"
    else
        echo "Gráfica: integrada (el driver NVIDIA no está activo)"
    fi
}

servicio() { timeout 10 ros2 service call "$@" | grep -oE "message='[^']*'" || echo "El carrito no responde. ¿Está andando?"; }

case "$orden" in
    explorar)
        mundo=almacen
        case "$1" in ''|*:=*) ;; *) mundo="$1"; shift ;; esac
        revisar_libre; preparar; grafica
        exec ros2 launch carrito explorar.launch.py "mundo:=$mundo" "resultados:=$WS/resultados" "$@" ;;
    patrullar)
        carpeta=''
        case "$1" in ''|*:=*) ;; *) carpeta="$(readlink -f "$1")"; shift ;; esac
        [ -z "$carpeta" ] && carpeta="$(ls -d "$WS"/resultados/*/ 2>/dev/null | tail -1)"
        carpeta="${carpeta%/}"
        if [ ! -f "$carpeta/mapa.yaml" ] || [ ! -f "$carpeta/estaciones.yaml" ]; then
            echo "No encuentro un mapa guardado. Primero: ./carrito.sh explorar"; exit 1
        fi
        # El mundo quedo anotado al explorar
        mundo="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["mundo"])' "$carpeta/resumen.json")" || exit 1
        revisar_libre; preparar; grafica
        echo "Mapa: $carpeta"
        exec ros2 launch carrito patrullar.launch.py "carpeta:=$carpeta" "mundo:=$mundo" "$@" ;;
    ir)
        [ -z "$1" ] && { echo "Falta el nombre: ./carrito.sh ir E3"; exit 1; }
        preparar; timeout 10 ros2 topic pub --once -w 1 /ir_a std_msgs/msg/String "{data: '${1//\'/}'}" >/dev/null \
            && echo "Enviado: ir a $1" || echo "El carrito no responde. ¿Está andando?" ;;
    pausar) preparar; servicio /explorador/activar std_srvs/srv/SetBool '{data: false}' ;;
    seguir) preparar; servicio /explorador/activar std_srvs/srv/SetBool '{data: true}' ;;
    ronda)  preparar; servicio /patrulla/iniciar std_srvs/srv/Trigger ;;
    parar)  preparar; servicio /patrulla/parar std_srvs/srv/Trigger ;;
    estado)
        preparar
        for t in /explorador/estado /patrulla/estado; do
            timeout 5 ros2 topic echo --once --qos-durability transient_local --qos-reliability reliable \
                --field data "$t" std_msgs/msg/String 2>/dev/null | grep '{' | sed "s#^#$t  #"
        done ;;
    *) ayuda ;;
esac
