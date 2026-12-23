#!/usr/bin/env python3
"""Genera laboratorio.world (cuartos con cajas) y almacen.world (modelos de models/)."""
import os
AQUI = os.path.dirname(os.path.abspath(__file__))

CABEZA = '''<?xml version="1.0"?>
<sdf version="1.6">
  <world name="{nombre}">
    <!-- Generado por generar_mundos.py -->
    <physics type="ode">
      <max_step_size>0.002</max_step_size>
      <real_time_update_rate>500</real_time_update_rate>
      <real_time_factor>1.0</real_time_factor>
    </physics>
    <plugin name="gazebo_ros_state" filename="libgazebo_ros_state.so">
      <ros><namespace>/gazebo</namespace></ros>
      <update_rate>10</update_rate>
    </plugin>
    <scene>
      <ambient>0.55 0.55 0.58 1</ambient>
      <background>0.62 0.68 0.74 1</background>
      <shadows>false</shadows>
    </scene>
    <light type="directional" name="sol">
      <cast_shadows>false</cast_shadows>
      <pose>0 0 10 0 0 0</pose>
      <diffuse>0.75 0.75 0.72 1</diffuse>
      <specular>0.15 0.15 0.15 1</specular>
      <direction>-0.4 0.25 -0.9</direction>
    </light>
    <light type="directional" name="relleno">
      <cast_shadows>false</cast_shadows>
      <pose>0 0 10 0 0 0</pose>
      <diffuse>0.28 0.30 0.34 1</diffuse>
      <specular>0 0 0 1</specular>
      <direction>0.6 -0.5 -0.5</direction>
    </light>
    <gui fullscreen="0">
      <camera name="user_camera"><pose>{camara}</pose></camera>
    </gui>
'''
PIE = '  </world>\n</sdf>\n'


def suelo(tam, visual=True):
    v = (f'<visual name="v"><geometry><box><size>{tam} {tam} 0.02</size></box></geometry>'
         '<pose>0 0 -0.01 0 0 0</pose><material><ambient>.42 .44 .47 1</ambient>'
         '<diffuse>.42 .44 .47 1</diffuse></material></visual>') if visual else ''
    return ('    <model name="suelo"><static>true</static><link name="link">'
            '<collision name="c"><geometry><plane><normal>0 0 1</normal>'
            f'<size>{tam} {tam}</size></plane></geometry></collision>{v}</link></model>\n')


def caja(nombre, x, y, sx, sy, alto, rgb):
    g = f'<geometry><box><size>{sx:g} {sy:g} {alto:g}</size></box></geometry>'
    return (f'    <model name="{nombre}"><static>true</static><pose>{x:g} {y:g} {alto/2:g} 0 0 0</pose>'
            f'<link name="link"><collision name="c">{g}</collision><visual name="v">{g}<material>'
            f'<ambient>{rgb} 1</ambient><diffuse>{rgb} 1</diffuse></material></visual></link></model>\n')


# --- Laboratorio: 10 x 8 m, pasillo central y cuatro cuartos ----------------
G = 0.12                                   # grosor de pared
PAREDES = [                                # x0, y0, x1, y1
    (-5, -4, 5, -4), (-5, 4, 5, 4), (-5, -4, -5, 4), (5, -4, 5, 4),
    (-5, 1, -3.6, 1), (-2.5, 1, 1.6, 1), (2.7, 1, 5, 1),
    (-5, -1, -1.9, -1), (-0.8, -1, 3.2, -1), (4.3, -1, 5, -1),
    (-0.5, 1, -0.5, 4), (0.8, -4, 0.8, -1),
]
MUEBLES = [                                # x, y, sx, sy, alto, color
    (-4.2, 3.3, 1.2, 0.7, 0.75, '.75 .45 .20'), (-1.6, 3.2, 0.6, 0.6, 0.6, '.20 .45 .70'),
    (3.9, 3.2, 1.4, 0.8, 0.75, '.75 .45 .20'), (0.6, 2.4, 0.5, 0.5, 0.9, '.75 .25 .20'),
    (-3.6, -3.2, 0.8, 0.8, 0.7, '.25 .55 .35'), (-1.0, -2.6, 0.5, 0.9, 0.8, '.20 .45 .70'),
    (2.6, -3.1, 1.6, 0.7, 0.75, '.75 .45 .20'), (4.4, -2.2, 0.5, 0.5, 0.6, '.75 .25 .20'),
]


def laboratorio():
    s = CABEZA.format(nombre='laboratorio', camara='-6.5 -7.5 8.5 0 0.75 0.85') + suelo(40)
    for i, (x0, y0, x1, y1) in enumerate(PAREDES):
        s += caja(f'pared_{i}', (x0+x1)/2, (y0+y1)/2, abs(x1-x0)+G, abs(y1-y0)+G, 0.9, '.86 .87 .88')
    for i, (x, y, sx, sy, h, c) in enumerate(MUEBLES):
        s += caja(f'mueble_{i}', x, y, sx, sy, h, c)
    return s + PIE


# --- Almacen: 14 x 21 m -----------------------------------------------------
MODELOS = [                                # modelo, x, y, z, giro
    ('WallB', 0, 0, 0, 0), ('GroundB', 0, 0, -0.090092, 0), ('ShelfF', -5.795143, -0.956635, 0, 0),
    ('ShelfE', 4.73156, 0.57943, 0, 0), ('ShelfE', 4.73156, -4.827049, 0, 0),
    ('ShelfE', 4.73156, -8.6651, 0, 0), ('ShelfD', 4.73156, -1.242668, 0, 0),
    ('ShelfD', 4.73156, -3.038551, 0, 0), ('ShelfD', 4.73156, -6.750542, 0, 0),
    ('ClutteringA', 5.708138, 8.616844, -0.017477, 0), ('ClutteringA', 3.408638, 8.616844, -0.017477, 0),
    ('ClutteringA', -1.491287, 5.222435, -0.017477, -1.583185),
    ('ClutteringC', 3.324959, 3.822449, -0.012064, 1.563871), ('ClutteringC', 5.54171, 3.816475, -0.015663, -1.583191),
    ('ClutteringC', 5.384239, 6.137154, 0, 3.15), ('ClutteringC', 3.236, 6.137154, 0, 3.15),
    ('ClutteringC', -1.573677, 2.301994, -0.015663, -3.133191), ('ClutteringC', -1.2196, 9.407, -0.015663, 1.563871),
    ('ClutteringD', -1.634682, -7.811813, -0.319559, 0), ('TrashCanC', -1.592441, 7.71542, 0, 0),
]


def almacen():
    s = CABEZA.format(nombre='almacen', camara='-11 -13 15 0 0.80 0.87') + suelo(60, visual=False)
    for i, (m, x, y, z, a) in enumerate(MODELOS):
        s += (f'    <include><name>{m}_{i}</name><uri>model://aws_robomaker_warehouse_{m}_01</uri>'
              f'<pose>{x:g} {y:g} {z:g} 0 0 {a:g}</pose></include>\n')
    return s + PIE


for n, f in (('laboratorio', laboratorio), ('almacen', almacen)):
    open(os.path.join(AQUI, n + '.world'), 'w').write(f())
    print(n + '.world')
