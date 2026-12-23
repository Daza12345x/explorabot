#!/usr/bin/env python3
"""Une las piezas de cad/stl (mm) en meshes/*.dae, cada una con su color.

Se usa DAE porque Gazebo Classic ignora los colores del URDF pero respeta los del DAE.
Las coordenadas se quedan en mm (el URDF escala por 0.001): Gazebo fusiona los vertices
que distan menos de 0.001 unidades, y en metros eso rompe las piezas pequenas.
Suaviza las normales entre caras casi paralelas para que las curvas no se vean facetadas.
"""
import os
import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
STL, DAE = os.path.join(AQUI, 'stl'), os.path.join(AQUI, '..', 'meshes')

BLANCO, GRAFITO, NEGRO = (.93, .94, .95), (.13, .14, .16), (.035, .035, .04)
NARANJA, CIAN, ALUMINIO = (1., .38, .04), (.05, .85, .95), (.68, .70, .73)
VERDE = (.04, .38, .18)

# salida: [(pieza, color, brilla)]
CONJUNTOS = {
    'chasis': [('carroceria', BLANCO, 0), ('banda_luz', CIAN, 1), ('segundo_piso', GRAFITO, 0),
               ('pedestal_lidar', NARANJA, 0), ('bateria', NARANJA, 0), ('placa', VERDE, 0),
               ('chips', NEGRO, 0)],
    'lidar': [('lidar', NEGRO, 0)],
    'camara': [('camara', ALUMINIO, 0), ('camara_lentes', NEGRO, 0)],
    'rueda': [('neumatico', NEGRO, 0), ('llanta', NARANJA, 0)],
}


def leer_stl(ruta):
    d = np.frombuffer(open(ruta, 'rb').read()[84:],
                      dtype=[('n', '<3f4'), ('v', '<9f4'), ('a', '<u2')])
    return d['v'].reshape(-1, 3, 3).astype(float)


def normales(tri, grados=32):
    cara = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])      # largo = area
    unit = cara / np.maximum(np.linalg.norm(cara, axis=1, keepdims=True), 1e-15)
    _, idx = np.unique(np.round(tri.reshape(-1, 3) * 1e3).astype(np.int64),
                       axis=0, return_inverse=True)
    idx = idx.reshape(-1)
    orden = np.argsort(idx, kind='stable')
    cortes = np.flatnonzero(np.diff(idx[orden])) + 1
    sal, lim = np.empty((len(tri) * 3, 3)), np.cos(np.radians(grados))
    for grupo in np.split(orden, cortes):
        c = grupo // 3
        vecinas = (unit[c] @ unit[c].T) > lim
        n = vecinas @ cara[c]
        sal[grupo] = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-15)
    return sal


def num(a):
    return ' '.join(f'{x:.6g}' for x in np.asarray(a).ravel())


def dae(nombre, piezas):
    efectos = mats = geos = nodos = ''
    total = 0
    for p, rgb, brilla in piezas:
        tri = leer_stl(os.path.join(STL, p + '.stl'))
        area = np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1)
        tri = tri[area > 1e-6]
        nor = normales(tri)
        pos, ip = np.unique(tri.reshape(-1, 3).round(3), axis=0, return_inverse=True)
        nor, inn = np.unique(nor.round(3), axis=0, return_inverse=True)
        indices = np.stack([ip.reshape(-1), inn.reshape(-1)], 1)
        total += len(tri)
        c = ' '.join(f'{x:.3f}' for x in rgb)
        emi = c if brilla else '0 0 0'
        efectos += (f'<effect id="{p}-fx"><profile_COMMON><technique sid="common"><phong>'
                    f'<emission><color>{emi} 1</color></emission><ambient><color>{c} 1</color></ambient>'
                    f'<diffuse><color>{c} 1</color></diffuse><specular><color>.15 .15 .15 1</color></specular>'
                    f'<shininess><float>20</float></shininess></phong></technique></profile_COMMON></effect>\n')
        mats += f'<material id="{p}-mat" name="{p}"><instance_effect url="#{p}-fx"/></material>\n'

        def fuente(sufijo, datos):
            return (f'<source id="{p}-{sufijo}"><float_array id="{p}-{sufijo}-a" count="{datos.size}">{num(datos)}'
                    f'</float_array><technique_common><accessor source="#{p}-{sufijo}-a" count="{len(datos)}" stride="3">'
                    '<param name="X" type="float"/><param name="Y" type="float"/><param name="Z" type="float"/>'
                    '</accessor></technique_common></source>')
        geos += (f'<geometry id="{p}-geo" name="{p}"><mesh>{fuente("pos", pos)}{fuente("nor", nor)}'
                 f'<vertices id="{p}-ver"><input semantic="POSITION" source="#{p}-pos"/></vertices>'
                 f'<triangles count="{len(tri)}" material="m"><input semantic="VERTEX" source="#{p}-ver" offset="0"/>'
                 f'<input semantic="NORMAL" source="#{p}-nor" offset="1"/><p>{" ".join(map(str, indices.ravel()))}</p>'
                 '</triangles></mesh></geometry>\n')
        nodos += (f'<node id="{p}" name="{p}"><instance_geometry url="#{p}-geo"><bind_material><technique_common>'
                  f'<instance_material symbol="m" target="#{p}-mat"/></technique_common></bind_material>'
                  '</instance_geometry></node>\n')
    xml = ('<?xml version="1.0" encoding="utf-8"?>\n'
           '<COLLADA xmlns="http://www.collada.org/2005/11/COLLADASchema" version="1.4.1">\n'
           '<asset><unit name="meter" meter="1"/><up_axis>Z_UP</up_axis></asset>\n'
           f'<library_effects>{efectos}</library_effects>\n<library_materials>{mats}</library_materials>\n'
           f'<library_geometries>{geos}</library_geometries>\n'
           f'<library_visual_scenes><visual_scene id="s" name="{nombre}">{nodos}</visual_scene></library_visual_scenes>\n'
           '<scene><instance_visual_scene url="#s"/></scene>\n</COLLADA>\n')
    open(os.path.join(DAE, nombre + '.dae'), 'w').write(xml)
    print(f'{nombre}.dae: {total} caras')


if __name__ == '__main__':
    os.makedirs(DAE, exist_ok=True)
    for n, piezas in CONJUNTOS.items():
        dae(n, piezas)
