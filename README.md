# Carrito explorador

Un carrito con LiDAR, cámara e IMU que entra a un lugar desconocido, **lo explora solo**, hace el mapa,
crea sus propias estaciones y las patrulla. Simulado con ROS 2 Humble y Gazebo Classic.

![Carrito](docs/carrito.png)

| Explorando | Ruta creada por el carrito |
|---|---|
| ![Recorrido](docs/recorrido.png) | ![Ruta](docs/ruta.png) |

## Uso

Desde `~/carrito_ws`:

```bash
./carrito.sh explorar               # demo completa en el almacén
./carrito.sh explorar laboratorio   # lugar pequeño, más rápido
./carrito.sh patrullar              # patrulla sobre el último mapa guardado, sin explorar
```

Con el carrito andando, desde otra terminal:

```bash
./carrito.sh ir E3                  # ir a una estación
./carrito.sh pausar                 # y: seguir, ronda, parar, estado
```

Cada exploración deja una carpeta en `~/carrito_ws/resultados/`:

| Archivo | Qué es |
|---|---|
| `mapa.pgm`, `mapa.yaml` | El mapa, en el formato de Nav2 |
| `estaciones.yaml` | Las estaciones. Se puede editar: cambiar nombres, mover o agregar puntos |
| `ruta.png`, `recorrido.png` | Imágenes de la patrulla y de la exploración |
| `exploracion.mp4` | Video del mapa creciendo |
| `resumen.json`, `patrulla.json` | Área, tiempo, distancia y estaciones visitadas |

## Cómo funciona

```
LiDAR ──> SLAM Toolbox ──> mapa ──> explorador ──> meta ──> Nav2 (Smac 2D + MPPI) ──> ruedas
ruedas ──> odometría ──┘                               └── al terminar: estaciones ──> patrulla
```

1. **Fronteras** (`carrito/fronteras.py`): busca los bordes entre lo libre y lo desconocido, descarta los
   que no alcanza o por donde no cabe, y prefiere los grandes y cercanos.
2. **Explorador** (`scripts/explorador.py`): va a la mejor frontera y vuelve a decidir cada segundo. Si una
   falla, la deja para un repaso final. Cuando no queda ninguna, vuelve al inicio y guarda todo.
3. **Estaciones** (`carrito/estaciones.py`): reparte puntos lo más separados posible y los ordena en una
   vuelta corta (vecino más cercano + 2-opt).
4. **Patrulla** (`scripts/patrulla.py`): recorre las estaciones o va a una por su nombre.

En RViz: en colores, las fronteras (verde es la mejor); el disco naranja es la meta; las líneas que salen
del carrito son las trayectorias que MPPI está evaluando.

## Desarrollo

```bash
./compilar.sh                       # compila en un entorno limpio, sin dev_ws
./probar.sh                         # pruebas de la lógica, sin Gazebo
src/carrito/cad/generar_mallas.sh               # rehace las mallas del modelo con FreeCAD
python3 src/carrito/worlds/generar_mundos.py            # rehace los mundos
```

## Créditos

- Basado en la plantilla de paquete de robot `my_bot` (Apache 2.0, ver `LICENSE.md`).
- Los modelos del almacén son de AWS RoboMaker; ver `models/ATRIBUCION.md`.
