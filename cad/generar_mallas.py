"""Genera las piezas STL del carrito con FreeCAD (sin ventana).

Uso:  ./cad/generar_mallas.sh
Unidades: mm. Luego cad/colorear.py las une en meshes/*.dae, con color.

Las medidas generales son las del my_bot original: chasis de 300 x 300 x 150,
ruedas de radio 50 y ancho 40. Aqui solo cambia el aspecto; las colisiones del
URDF siguen siendo cajas, cilindros y esferas.
"""
import math
import os

import FreeCAD as App
import MeshPart
import Part

V = App.Vector
SALIDA = os.environ["CARRITO_MESHES"]


def guardar(nombre, forma, fino=0.15, angulo=0.35):
    malla = MeshPart.meshFromShape(Shape=forma, LinearDeflection=fino,
                                   AngularDeflection=angulo, Relative=False)
    malla.write(os.path.join(SALIDA, nombre + ".stl"))
    c = forma.BoundBox
    print(f"{nombre}: {malla.CountFacets} caras  "
          f"x[{c.XMin:.0f},{c.XMax:.0f}] y[{c.YMin:.0f},{c.YMax:.0f}] z[{c.ZMin:.0f},{c.ZMax:.0f}]")


def losa(x0, x1, y, z0, z1, radio, bisel=0.0):
    """Caja con esquinas verticales redondeadas y, si se pide, borde superior suave."""
    s = Part.makeBox(x1 - x0, 2 * y, z1 - z0, V(x0, -y, z0))
    verticales = [e for e in s.Edges if abs(e.tangentAt(e.FirstParameter).z) > 0.99]
    s = s.makeFillet(radio, verticales)
    if bisel:
        arriba = [e for e in s.Edges
                  if abs(e.BoundBox.ZMin - z1) < 1e-6 and abs(e.BoundBox.ZMax - z1) < 1e-6]
        s = s.makeFillet(bisel, arriba)
    return s


def cil(r, h, x=0, y=0, z=0, eje=V(0, 0, 1)):
    return Part.makeCylinder(r, h, V(x, y, z), eje)


# --- Carroceria (marco: chassis) -------------------------------------------
cuerpo = losa(0, 300, 150, 0, 88, 45, 10)
# canal perimetral para la banda de luz
canal = losa(-5, 305, 155, 52, 60, 50).cut(losa(3, 297, 147, 50, 62, 42))
cuerpo = cuerpo.cut(canal)
# hueco de las ruedas (eje en x=100, z=0)
for lado in (1, -1):
    y0 = 136 if lado > 0 else -160
    cuerpo = cuerpo.cut(cil(60, 24, 100, y0, 0, V(0, 1, 0)))
# rejillas traseras y laterales
for i in range(5):
    cuerpo = cuerpo.cut(Part.makeBox(8, 90, 3, V(-1, -45, 14 + 7 * i)))
    for lado in (1, -1):
        cuerpo = cuerpo.cut(Part.makeBox(60, 8, 3, V(180, 143 if lado > 0 else -151, 14 + 7 * i)))
guardar("carroceria", cuerpo)

banda = losa(0.8, 299.2, 149.2, 52.5, 59.5, 44.2).cut(losa(3, 297, 147, 50, 62, 42))
for lado in (1, -1):
    y0 = 136 if lado > 0 else -160
    banda = banda.cut(cil(60, 24, 100, y0, 0, V(0, 1, 0)))
guardar("banda_luz", banda)

# --- Segundo piso -----------------------------------------------------------
tapa = losa(8, 292, 142, 138, 150, 42, 3)
for i in range(-3, 4):
    if i:
        ranura = Part.makeBox(60, 8, 30, V(205, 15 * i * 2 - 4, 130))
        tapa = tapa.cut(ranura)
piezas = [tapa]
for x in (45, 150, 255):
    for y in (-112, 112):
        piezas.append(cil(6, 54, x, y, 86))
        piezas.append(cil(9, 4, x, y, 86))
piso = piezas[0]
for p in piezas[1:]:
    piso = piso.fuse(p)
guardar("segundo_piso", piso)

# --- Bateria y placa entre los dos pisos (marco: chassis) -------------------
guardar("bateria", losa(35, 155, 80, 88, 128, 6, 3))
placa = Part.makeBox(85, 120, 4, V(170, -60, 95))
guardar("placa", placa)
chips = Part.makeBox(28, 28, 4, V(185, -30, 99))
for x, y, a, b, h in ((225, -20, 16, 16, 3), (180, 15, 20, 34, 9), (215, 20, 30, 12, 6)):
    chips = chips.fuse(Part.makeBox(a, b, h, V(x, y, 99)))
guardar("chips", chips)

# --- Pedestal del LiDAR (marco: chassis, centro en x=100) -------------------
pedestal = Part.makeCone(58, 46, 15, V(100, 0, 150))
guardar("pedestal_lidar", pedestal)

# --- LiDAR (marco: laser_frame, centro en el origen) ------------------------
lid = cil(44, 14, z=-20).fuse(cil(34, 6, z=-6)).fuse(cil(41, 20, z=0))
lid = lid.removeSplitter()
arriba = [e for e in lid.Edges if e.BoundBox.ZMin > 19.9]
lid = lid.makeFillet(5, arriba)
guardar("lidar", lid)

# --- Camara (marco: camera_link, mira hacia +x) -----------------------------
cam = Part.makeBox(20, 92, 25, V(-10, -46, -12.5))
cam = cam.makeFillet(9, [e for e in cam.Edges if abs(e.tangentAt(e.FirstParameter).x) > 0.99])
guardar("camara", cam)
lentes = None
for y, r in ((-30, 7), (-8, 5), (12, 5), (32, 7)):
    c = cil(r, 3, 9, y, 0, V(1, 0, 0))
    lentes = c if lentes is None else lentes.fuse(c)
guardar("camara_lentes", lentes)

# --- Rueda (marco: *_wheel, eje en z) ---------------------------------------
R, ANCHO, R_LLANTA = 50.0, 40.0, 35.0
neum = cil(R, ANCHO, z=-ANCHO / 2)
neum = neum.makeFillet(5, [e for e in neum.Edges if e.BoundBox.XLength > 90])
neum = neum.cut(cil(R_LLANTA, ANCHO + 2, z=-ANCHO / 2 - 1))
for i in range(20):                       # dibujo: tacos alternados
    a = 360.0 / 20 * i
    z0 = -ANCHO / 2 - 1 if i % 2 else 2
    taco = Part.makeBox(4, 3.5, ANCHO / 2 - 1, V(R - 2.5, -1.75, z0))
    taco.rotate(V(0, 0, 0), V(0, 0, 1), a)
    neum = neum.cut(taco)
guardar("neumatico", neum)

aro = cil(R_LLANTA + 0.2, 32, z=-16).cut(cil(29, 34, z=-17))
llanta = aro.fuse(cil(10, 34, z=-17))
for i in range(5):
    radio = Part.makeBox(24, 7, 10, V(8, -3.5, 5))
    radio2 = Part.makeBox(24, 7, 10, V(8, -3.5, -15))
    for s in (radio, radio2):
        s.rotate(V(0, 0, 0), V(0, 0, 1), 72 * i)
        llanta = llanta.fuse(s)
llanta = llanta.cut(cil(3, 40, z=-20))
guardar("llanta", llanta)
print("LISTO")
