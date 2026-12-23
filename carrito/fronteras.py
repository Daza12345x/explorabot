"""Exploracion por fronteras, sin ROS: solo NumPy y OpenCV.

Una frontera es el borde entre lo libre ya visto y lo desconocido. Ir a una
frontera ensena al carrito algo nuevo; cuando no queda ninguna alcanzable, el
mapa esta completo.

La rejilla es la de nav_msgs/OccupancyGrid: grid[fila, columna] = grid[y, x],
-1 desconocido, 0 libre, 100 ocupado.
"""
from dataclasses import dataclass

import cv2
import numpy as np

LIBRE_MAX = 30
OCUPADO_MIN = 60

_CRUZ = cv2.getStructuringElement(cv2.MORPH_CROSS, (3, 3))
_CUADRO = np.ones((3, 3), np.uint8)


@dataclass
class Rejilla:
    """Mapa con su escala. Convierte entre metros (x, y) y celdas (fila, columna)."""
    datos: np.ndarray
    resolucion: float
    x0: float = 0.0
    y0: float = 0.0

    def celda(self, x, y):
        return (int(np.floor((y - self.y0) / self.resolucion)),
                int(np.floor((x - self.x0) / self.resolucion)))

    def metros(self, fila, columna):
        return (self.x0 + (columna + 0.5) * self.resolucion,
                self.y0 + (fila + 0.5) * self.resolucion)

    def dentro(self, fila, columna):
        return 0 <= fila < self.datos.shape[0] and 0 <= columna < self.datos.shape[1]

    @property
    def ocupado(self):
        return self.datos >= OCUPADO_MIN

    @property
    def libre(self):
        """Libre, tapando los huecos de una celda que quedan entre rayos del LiDAR."""
        libre = ((self.datos >= 0) & (self.datos <= LIBRE_MAX)).astype(np.uint8)
        cerrado = cv2.morphologyEx(libre, cv2.MORPH_CLOSE, _CUADRO).astype(bool)
        return cerrado & ~self.ocupado

    @property
    def area_libre(self):
        return float(((self.datos >= 0) & (self.datos <= LIBRE_MAX)).sum()) * self.resolucion ** 2


@dataclass
class Frontera:
    centro: tuple        # (x, y) de la celda de frontera mas cercana al centro del grupo
    meta: tuple          # (x, y) a donde mandar el carrito
    tamano: float        # largo aproximado, m
    distancia: float     # recorrido hasta la meta, m
    puntaje: float
    celdas: np.ndarray   # (n, 2) filas y columnas


def holgura(rejilla):
    """Distancia (m) de cada celda al obstaculo conocido mas cercano."""
    libre_de_obstaculo = (~rejilla.ocupado).astype(np.uint8)
    if libre_de_obstaculo.all():
        return np.full(libre_de_obstaculo.shape, np.inf, np.float32)
    return cv2.distanceTransform(libre_de_obstaculo, cv2.DIST_L2, 5) * rejilla.resolucion


def espacio_visto(rejilla):
    """Distancia (m) de cada celda a lo que no se sabe libre: obstaculo, desconocido o el
    borde del mapa, que a veces se corta justo en una pared y no la incluye."""
    libre = np.pad(rejilla.libre.astype(np.uint8), 1)
    return cv2.distanceTransform(libre, cv2.DIST_L2, 5)[1:-1, 1:-1] * rejilla.resolucion


def distancias(paso, inicios, resolucion, limite=np.inf):
    """Recorrido (m) desde `inicios` a cada celda de `paso`; inf si no se llega.

    Es una onda que crece por dilatacion alternando cruz y cuadro, lo que da
    octagonos: a menos de un 8 % de la distancia real y muy rapido.
    """
    mascara = paso.astype(np.uint8)
    onda = np.zeros_like(mascara)
    for f, c in inicios:
        onda[f, c] = 1
    mascara |= onda
    dist = np.full(paso.shape, np.inf, np.float32)
    dist[onda > 0] = 0.0
    recorrido, k = 0.0, 0
    while recorrido < limite:
        nueva = cv2.dilate(onda, _CRUZ if k % 2 == 0 else _CUADRO) & mascara
        k += 1
        recorrido += resolucion
        cambio = (nueva > 0) & (onda == 0)
        if not cambio.any():
            # una cruz puede no avanzar donde un cuadro si: probar los dos antes de parar
            nueva = cv2.dilate(onda, _CUADRO) & mascara
            cambio = (nueva > 0) & (onda == 0)
            if not cambio.any():
                break
        dist[cambio] = recorrido
        onda = nueva
    return dist


def celda_cercana(mascara, fila, columna, radio):
    """La celda verdadera de `mascara` mas cercana, a lo sumo a `radio` celdas."""
    r = int(np.ceil(radio))
    f0, c0 = max(0, fila - r), max(0, columna - r)
    fs, cs = np.nonzero(mascara[f0:fila + r + 1, c0:columna + r + 1])
    if len(fs) == 0:
        return None
    d2 = (fs + f0 - fila) ** 2 + (cs + c0 - columna) ** 2
    i = int(np.argmin(d2))
    return (int(fs[i] + f0), int(cs[i] + c0)) if d2[i] <= radio ** 2 else None


def buscar_fronteras(rejilla, robot, radio=0.24, holgura_meta=0.32, tamano_min=0.45,
                     acercamiento=0.9, abertura_min=0.68, meta_segura=True, descartadas=()):
    """Fronteras alcanzables desde `robot` (x, y), de mayor a menor puntaje.

    radio          radio del carrito, m
    holgura_meta   espacio libre que se pide alrededor de la meta, m
    tamano_min     se ignoran las mas pequenas: por ahi no cabe el carrito, m
    acercamiento   la meta queda a lo sumo a esta distancia de la frontera, m
    abertura_min   ancho para que valga la pena ir a mirar; el carrito mide 0.40 m
    meta_segura    preferir metas donde el carrito cabe entero en espacio ya visto: pegado
                   a lo desconocido el planificador puede no encontrar camino
    descartadas    pares (centro, meta) que ya fallaron
    """
    res = rejilla.resolucion
    libre = rejilla.libre
    despeje = holgura(rejilla)
    paso = libre & (despeje > radio)

    fila, col = rejilla.celda(*robot)
    if not rejilla.dentro(fila, col):
        return []
    # El carrito puede estar pegado a algo: salir desde la celda valida mas cercana
    inicio = celda_cercana(paso, fila, col, 0.6 / res)
    if inicio is None:
        return []
    dist = distancias(paso, [inicio], res)
    llega = np.isfinite(dist)

    desconocido = (~libre & ~rejilla.ocupado).astype(np.uint8)
    borde = libre & (cv2.dilate(desconocido, _CRUZ) > 0)
    # Un borde pegado a una pared es ruido del LiDAR, no una abertura
    borde &= despeje > 1.5 * res
    n, etiquetas, datos, _ = cv2.connectedComponentsWithStats(borde.astype(np.uint8), connectivity=8)

    metas_validas = llega & (despeje > holgura_meta)
    seguras = metas_validas & (espacio_visto(rejilla) > radio)
    opciones = ([seguras] if meta_segura else []) + [metas_validas, llega]
    margen = int(np.ceil(acercamiento / res)) + 1
    salida = []
    for i in range(1, n):
        x, y, ancho, alto, area = datos[i]
        tamano = max(area, np.hypot(ancho, alto)) * res
        if tamano < tamano_min:
            continue
        f0, c0 = max(0, y - margen), max(0, x - margen)
        ventana = np.s_[f0:y + alto + margen, c0:x + ancho + margen]
        grupo = (etiquetas[ventana] == i)
        if despeje[ventana][grupo].max() <= abertura_min / 2:
            continue                                # rincon tras un mueble: no cabe
        fs, cs = np.nonzero(grupo)
        medio = np.argmin((fs - fs.mean()) ** 2 + (cs - cs.mean()) ** 2)
        fc, cc = int(fs[medio]), int(cs[medio])
        centro = rejilla.metros(fc + f0, cc + c0)
        if any(np.hypot(centro[0] - a[0], centro[1] - a[1]) < 0.5 for a, _ in descartadas):
            continue

        # Cerca por espacio libre: en linea recta podria quedar al otro lado de una pared
        cerca = np.isfinite(distancias(libre[ventana], zip(fs, cs), res, acercamiento))
        for validas in opciones:
            mf, mc = np.nonzero(cerca & validas[ventana])
            if len(mf):
                break
        else:
            continue
        d_frontera = np.hypot(mf - fc, mc - cc) * res
        d_robot = dist[ventana][mf, mc]
        j = int(np.argmin(d_frontera + 0.25 * d_robot))
        d = float(d_robot[j])
        meta = rejilla.metros(mf[j] + f0, mc[j] + c0)
        if any(np.hypot(meta[0] - b[0], meta[1] - b[1]) < 0.35 for _, b in descartadas):
            continue
        # Grande y cerca primero. La raiz evita cruzar todo el mapa por una enorme.
        puntaje = float(np.sqrt(tamano) / (1.0 + d))
        salida.append(Frontera(centro, meta, float(tamano), d, puntaje,
                               np.stack([fs + f0, cs + c0], 1)))
    return sorted(salida, key=lambda f: -f.puntaje)
