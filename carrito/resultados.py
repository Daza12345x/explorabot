"""Mapa, imagenes y video de una exploracion. Sin ROS: NumPy, OpenCV, PIL y ffmpeg."""
import json
import os
import shutil
import subprocess
import tempfile

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from carrito.fronteras import OCUPADO_MIN, Rejilla

# Colores RGB
FONDO, LIBRE, PARED = (17, 24, 39), (226, 232, 240), (30, 41, 59)
BORDE, RUTA, FRONTERA = (56, 189, 248), (249, 115, 22), (34, 211, 238)
CARRITO, TEXTO, TENUE = (249, 115, 22), (241, 245, 249), (148, 163, 184)
VERDE = (34, 197, 94)

_FUENTES = '/usr/share/fonts/truetype/dejavu/DejaVuSans{}.ttf'


def fuente(tam, negrita=False):
    try:
        return ImageFont.truetype(_FUENTES.format('-Bold' if negrita else ''), tam)
    except OSError:
        return ImageFont.load_default()


def guardar_mapa(rejilla, carpeta, nombre='mapa'):
    """mapa.pgm + mapa.yaml, como los de nav2_map_saver."""
    g = rejilla.datos
    img = np.full(g.shape, 205, np.uint8)
    img[(g >= 0) & (g <= 25)] = 254
    img[g >= 65] = 0
    cv2.imwrite(os.path.join(carpeta, nombre + '.pgm'), img[::-1])
    ruta = os.path.join(carpeta, nombre + '.yaml')
    with open(ruta, 'w') as f:
        f.write(f'image: {nombre}.pgm\nmode: trinary\nresolution: {rejilla.resolucion:.3f}\n'
                f'origin: [{rejilla.x0:.3f}, {rejilla.y0:.3f}, 0]\nnegate: 0\n'
                'occupied_thresh: 0.65\nfree_thresh: 0.25\n')
    return ruta


class Lienzo:
    """Dibuja mapas siempre con el mismo encuadre, aunque el mapa vaya creciendo."""

    def __init__(self, rejilla, ancho=1280, alto=720, panel=340, margen=0.6):
        fs, cs = np.nonzero(rejilla.datos >= 0)
        x0, y0 = rejilla.metros(fs.min(), cs.min())
        x1, y1 = rejilla.metros(fs.max(), cs.max())
        self.giro = (y1 - y0) > (x1 - x0)          # mapa alto: se acuesta para llenar el cuadro
        self.caja = (x0 - margen, y0 - margen, x1 + margen, y1 + margen)
        w, h = self.caja[2] - self.caja[0], self.caja[3] - self.caja[1]
        if self.giro:
            w, h = h, w
        self.ancho, self.alto, self.panel = ancho, alto, panel
        self.escala = min((ancho - panel - 40) / w, (alto - 40) / h)
        self.ox = panel + (ancho - panel - w * self.escala) / 2
        self.oy = (alto - h * self.escala) / 2

    def px(self, x, y):
        if self.giro:                              # +y del mapa hacia la derecha
            return (self.ox + (y - self.caja[1]) * self.escala, self.oy + (x - self.caja[0]) * self.escala)
        return (self.ox + (x - self.caja[0]) * self.escala, self.oy + (self.caja[3] - y) * self.escala)

    def mapa(self, rejilla):
        g = rejilla.datos
        color = np.zeros(g.shape + (3,), np.uint8)
        color[:] = FONDO
        color[(g >= 0) & (g < OCUPADO_MIN)] = LIBRE
        ocupado = cv2.dilate((g >= OCUPADO_MIN).astype(np.uint8), np.ones((2, 2), np.uint8)) > 0
        color[ocupado] = PARED
        h, w = g.shape
        r = rejilla.resolucion
        esquinas = [(rejilla.x0, rejilla.y0), (rejilla.x0 + w * r, rejilla.y0), (rejilla.x0, rejilla.y0 + h * r)]
        m = cv2.getAffineTransform(np.float32([(0, 0), (w, 0), (0, h)]),
                                   np.float32([self.px(*e) for e in esquinas]))
        return Image.fromarray(cv2.warpAffine(color, m, (self.ancho, self.alto), flags=cv2.INTER_AREA,
                                              borderMode=cv2.BORDER_CONSTANT, borderValue=FONDO))

    def linea(self, d, puntos, color, grosor):
        if len(puntos) > 1:
            d.line([self.px(*p[:2]) for p in puntos], fill=color, width=grosor, joint='curve')

    def carrito(self, d, x, y, giro):
        r = max(8, 0.24 * self.escala)
        cx, cy = self.px(x, y)
        fx, fy = self.px(x + np.cos(giro), y + np.sin(giro))
        a = np.arctan2(fy - cy, fx - cx)
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=CARRITO, outline=(255, 255, 255), width=2)
        d.polygon([(cx + r * .75 * np.cos(a + k), cy + r * .75 * np.sin(a + k)) for k in (0, 2.4, -2.4)],
                  fill=(255, 255, 255))

    def panel_texto(self, d, titulo, filas, pie=''):
        d.rectangle([0, 0, self.panel - 20, self.alto], fill=(11, 17, 30))
        d.text((28, 34), 'CARRITO', font=fuente(15, True), fill=BORDE)
        y = 60
        for linea in titulo.split('\n'):
            d.text((28, y), linea, font=fuente(28, True), fill=TEXTO)
            y += 36
        y += 26
        for nombre, valor in filas:
            d.text((28, y), nombre, font=fuente(15), fill=TENUE)
            d.text((28, y + 20), valor, font=fuente(30, True), fill=TEXTO)
            y += 78
        if pie:
            d.multiline_text((28, self.alto - 66), pie, font=fuente(13), fill=TENUE, spacing=6)


def reloj(s):
    return f'{int(s) // 60}:{int(s) % 60:02d}'


def cuadro(lienzo, rejilla, camino, pose, fronteras, segundos, metros, titulo='Explorando'):
    img = lienzo.mapa(rejilla)
    d = ImageDraw.Draw(img)
    r = max(1, int(0.05 * lienzo.escala))
    for x, y in fronteras:
        a, b = lienzo.px(x, y)
        d.rectangle([a - r, b - r, a + r, b + r], fill=FRONTERA)
    lienzo.linea(d, camino, RUTA, 3)
    lienzo.carrito(d, *pose)
    lienzo.panel_texto(d, titulo, [
        ('Área descubierta', f'{rejilla.area_libre:.0f} m²'), ('Tiempo', reloj(segundos)),
        ('Recorrido', f'{metros:.1f} m')], 'En celeste, el borde\nde lo desconocido' if fronteras else 'En naranja, el recorrido\nde la exploración')
    return img


def imagen_ruta(lienzo, rejilla, camino, ruta, vuelta, tramos):
    img = lienzo.mapa(rejilla)
    d = ImageDraw.Draw(img)
    lienzo.linea(d, camino, (186, 200, 218), 2)
    for t in tramos:
        lienzo.linea(d, t, VERDE, 4)
    f = fuente(16, True)
    for e in ruta:
        x, y = lienzo.px(e['x'], e['y'])
        color = CARRITO if e['nombre'] == 'Base' else VERDE
        d.ellipse([x - 10, y - 10, x + 10, y + 10], fill=color, outline=(255, 255, 255), width=3)
        w = d.textlength(e['nombre'], font=f)
        # la etiqueta va a la derecha, o a la izquierda si no cabe
        ex = x + 16 if x + 24 + w < lienzo.ancho else x - 24 - w
        d.rounded_rectangle([ex - 5, y - 12, ex + w + 5, y + 12], 5, fill=(11, 17, 30))
        d.text((ex, y), e['nombre'], font=f, fill=TEXTO, anchor='lm')
    lienzo.panel_texto(d, 'Ruta de\npatrulla', [
        ('Estaciones', str(len(ruta))), ('Vuelta completa', f'{vuelta:.0f} m'),
        ('Área del mapa', f'{rejilla.area_libre:.0f} m²')], 'En gris, el recorrido\nde la exploración')
    return img


def video(lienzo, historia, archivo, segundos_max=30, fps=15):
    """historia: [(rejilla, camino, pose, fronteras, segundos, metros)] -> mp4."""
    ffmpeg = shutil.which('ffmpeg')
    if not ffmpeg or len(historia) < 2:
        return False
    salto = max(1, int(np.ceil(len(historia) / (segundos_max * fps))))
    cuadros = historia[::salto]
    if cuadros[-1] is not historia[-1]:
        cuadros.append(historia[-1])
    with tempfile.TemporaryDirectory() as tmp:
        for i, c in enumerate(cuadros):
            fin = i == len(cuadros) - 1
            cuadro(lienzo, *c, titulo='Mapa\ncompleto' if fin else 'Explorando').save(
                os.path.join(tmp, f'{i:05d}.png'), compress_level=1)
        orden = [ffmpeg, '-y', '-loglevel', 'error', '-framerate', str(fps), '-i', os.path.join(tmp, '%05d.png'),
                 '-vf', 'tpad=stop_mode=clone:stop_duration=2', '-c:v', 'libx264', '-crf', '20',
                 '-pix_fmt', 'yuv420p', '-movflags', '+faststart', archivo]
        r = subprocess.run(orden, capture_output=True, text=True, timeout=180)
    if r.returncode:
        raise RuntimeError('ffmpeg: ' + r.stderr.strip()[-300:])
    return True


def resumen(archivo, **datos):
    with open(archivo, 'w') as f:
        json.dump(datos, f, ensure_ascii=False, indent=2)
        f.write('\n')


def copiar_rejilla(rejilla):
    return Rejilla(rejilla.datos.copy(), rejilla.resolucion, rejilla.x0, rejilla.y0)
