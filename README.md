<h1 align="center">ExploraBot</h1>

<p align="center">
<b>Entra a un lugar que no conoce, hace el mapa solo y crea su propia ruta de patrulla.</b><br>
Robot móvil autónomo con LiDAR, simulado en ROS 2 y Gazebo.
</p>

<p align="center">
  <img alt="ROS 2 Humble" src="https://img.shields.io/badge/ROS%202-Humble-22314e">
  <img alt="Gazebo Classic 11" src="https://img.shields.io/badge/Gazebo-Classic%2011-f58113">
  <img alt="Nav2 con MPPI" src="https://img.shields.io/badge/Nav2-Smac%202D%20%2B%20MPPI-0ea5e9">
  <img alt="Python 3.10" src="https://img.shields.io/badge/Python-3.10-3776ab">
  <a href="https://github.com/Daza12345x/explorabot/actions/workflows/pruebas.yml"><img alt="Pruebas" src="https://github.com/Daza12345x/explorabot/actions/workflows/pruebas.yml/badge.svg"></a>
  <a href="LICENSE.md"><img alt="Licencia Apache 2.0" src="https://img.shields.io/badge/Licencia-Apache%202.0-64748b"></a>
</p>

[![ExploraBot recorre un almacén mientras el mapa aparece a su derecha](docs/demo.gif)](https://cdn.jsdelivr.net/gh/Daza12345x/explorabot@main/docs/demo.mp4)

<p align="center">
  <a href="https://cdn.jsdelivr.net/gh/Daza12345x/explorabot@main/docs/demo.mp4"><b>▶ Ver el video completo</b></a> ·
  <a href="#resultados">Resultados</a> ·
  <a href="#cómo-funciona">Cómo funciona</a> ·
  <a href="#pruébalo">Pruébalo</a> ·
  <a href="#estado-del-proyecto">Estado</a> ·
  <a href="README.en.md">English</a>
</p>

Nadie le da un mapa ni lo maneja. El robot busca los bordes entre lo que ya vio y lo que le falta,
decide a cuál ir y repite hasta que no queda nada por descubrir. Después reparte estaciones por el
mapa, las ordena en una vuelta corta y las patrulla.

## Lo más destacado

- **Exploración autónoma por fronteras**, escrita desde cero en Python: elige el siguiente destino por
  tamaño, distancia real de recorrido y espacio para maniobrar.
- **Navegación con MPPI**: simula mil trayectorias en cada ciclo de control y mezcla las mejores.
- **SLAM en vivo** con un LiDAR de 360°, sin mapa previo.
- **Estaciones y ruta automáticas**: puntos bien separados, ordenados con vecino más cercano y 2-opt.
- **Informe al terminar**: mapa, imágenes, datos y un video del mapa creciendo.
- **Modelo propio** en URDF, con mallas generadas por código en FreeCAD.
- **Pruebas automatizadas** de la lógica de exploración y rutas, sin necesidad de ROS.

## Resultados

Una ejecución en cada mundo, medida contra la posición y las paredes reales del simulador:

| | Almacén (14 × 21 m) | Laboratorio (10 × 8 m) |
|---|---|---|
| Área explorada | 236 m² | 65 m² |
| Tiempo de exploración | 3 min 19 s | 2 min 46 s |
| Destinos fallidos | 0 de 28 | 0 de 21 |
| Error medio de las paredes del mapa | 3,0 cm | 1,1 cm |
| Error medio de posición del robot | 1,6 cm | 1,6 cm |
| Estaciones visitadas | 7 de 7 | 7 de 7 |
| Distancia mínima a un obstáculo | 12 cm | 7 cm |
| Choques | 0 | 0 |

El video es otra ejecución en el almacén: 3 min 6 s de exploración, 0 destinos fallidos de 31 y 7 de 7 estaciones.

| Recorrido de exploración | Ruta que creó el robot |
|---|---|
| ![Mapa del almacén con el recorrido en naranja](docs/recorrido.png) | ![Mapa con siete estaciones unidas por una ruta verde](docs/ruta.png) |

## Cómo funciona

```mermaid
flowchart LR
    L["LiDAR 360°"] --> S["SLAM Toolbox"]
    O["Odometría<br/>de ruedas"] --> S
    S -- mapa --> E["Explorador<br/>fronteras"]
    E -- destino --> N["Nav2<br/>Smac 2D + MPPI"]
    N --> R["Ruedas"]
    R -.-> O
    E -- mapa completo --> P["Estaciones<br/>y patrulla"]
    P -- destino --> N
```

| Paso | Qué hace | Código |
|---|---|---|
| **1. Fronteras** | Halla los bordes entre lo libre y lo desconocido, y descarta los inalcanzables o demasiado angostos | [`carrito/fronteras.py`](carrito/fronteras.py) |
| **2. Explorador** | Va a la mejor frontera y vuelve a decidir cada segundo. Si una falla, la deja para un repaso final | [`scripts/explorador.py`](scripts/explorador.py) |
| **3. Estaciones** | Reparte puntos por el mapa y los ordena en una vuelta corta | [`carrito/estaciones.py`](carrito/estaciones.py) |
| **4. Patrulla** | Recorre las estaciones, o va a una por su nombre | [`scripts/patrulla.py`](scripts/patrulla.py) |

Durante la patrulla, cada estación visitada pasa a verde:

![El robot patrulla el almacén y las estaciones del mapa se ponen verdes](docs/patrulla.gif)

<p align="center"><img alt="ExploraBot en Gazebo" src="docs/carrito.png" width="640"></p>

## Pruébalo

Necesitas Ubuntu 22.04 con [ROS 2 Humble](https://docs.ros.org/en/humble/Installation.html).

```bash
git clone https://github.com/Daza12345x/explorabot.git
cd explorabot
rosdep install --from-paths . --ignore-src -y --rosdistro humble    # solo la primera vez
./carrito.sh explorar
```

La primera vez compila solo; después se abren Gazebo y RViz, y el robot empieza a explorar.

| Orden | Qué hace |
|---|---|
| `./carrito.sh explorar` | Demo completa en el almacén |
| `./carrito.sh explorar laboratorio` | Lo mismo en un lugar más pequeño |
| `./carrito.sh patrullar` | Patrulla sobre el último mapa guardado, sin explorar |
| `./carrito.sh ir E3` | Va a una estación (con el robot andando, desde otra terminal) |
| `./carrito.sh pausar` | También: `seguir`, `ronda`, `parar` y `estado` |
| `./probar.sh` | Pruebas automatizadas; no necesita ROS |

Si tu equipo es modesto, agrega `gui:=false` para no abrir la ventana de Gazebo.

### Qué deja cada exploración

En `ws/resultados/` (o en `resultados/` de tu workspace, si clonaste dentro de `src/`):

| Archivo | Contenido |
|---|---|
| `mapa.pgm`, `mapa.yaml` | El mapa, en el formato de Nav2 |
| `estaciones.yaml` | Las estaciones. Se puede editar: cambiar nombres, mover o agregar puntos |
| `ruta.png`, `recorrido.png` | Las imágenes de arriba |
| `exploracion.mp4` | Video del mapa creciendo |
| `resumen.json`, `patrulla.json` | Área, tiempos, distancias y estaciones visitadas |

### Estructura del repositorio

| Carpeta | Contenido |
|---|---|
| [`carrito/`](carrito) | Lógica de exploración, rutas y resultados |
| [`scripts/`](scripts) | Nodos de ROS 2 |
| [`launch/`](launch), [`config/`](config) | Arranque y parámetros de Nav2, SLAM y RViz |
| [`description/`](description), [`meshes/`](meshes), [`cad/`](cad) | Modelo del robot y cómo se generan sus mallas |
| [`worlds/`](worlds), [`models/`](models) | Mundos de Gazebo |
| [`test/`](test) | Pruebas automatizadas |

## Estado del proyecto

- **Hecho:** exploración, mapa, estaciones y patrulla en simulación, en dos mundos.
- **Pendiente:** probarlo en un robot físico. El paquete conserva los archivos para una base con Arduino
  (`diffdrive_arduino`), pero no se han probado con esta versión.
- **Límites conocidos:** el LiDAR solo ve a 23,5 cm del suelo, así que no detecta objetos más bajos ni
  repisas altas, y no se ha probado con personas u objetos en movimiento. Si el equipo va saturado, el robot
  puede quedarse quieto unos segundos y dejar una frontera para el repaso final.

## Créditos

- Parte de la plantilla [`my_bot`](https://github.com/joshnewans/my_bot) de Josh Newans (Articulated Robotics).
- Los modelos del almacén vienen de AWS RoboMaker y [bcr_bot](https://github.com/blackcoffeerobotics/bcr_bot);
  ver [`models/ATRIBUCION.md`](models/ATRIBUCION.md).
- Desarrollado con ayuda de [Claude Code](https://claude.com/claude-code).

Licencia [Apache 2.0](LICENSE.md).
