#!/usr/bin/env python3
"""Explora solo un lugar desconocido y deja el mapa, las estaciones y el video.

Elige la mejor frontera (carrito/fronteras.py), manda al carrito con Nav2 y vuelve a
elegir cada vez que el mapa cambia. Cuando no queda ninguna, regresa al inicio.

  /explorador/activar  std_srvs/SetBool    pausar (false) o seguir (true)
  /explorador/estado   std_msgs/String     estado en JSON
  /explorador/marcas   MarkerArray         fronteras, meta, luz y texto para RViz
  /explorador/camino   nav_msgs/Path       por donde ha pasado
  /exploracion/lista   std_msgs/String     carpeta de resultados, al terminar
"""
import json
import math
import os
import time

import numpy as np
import rclpy
from geometry_msgs.msg import PoseStamped
from nav_msgs.msg import OccupancyGrid, Path
from rclpy.node import Node
from std_msgs.msg import String
from std_srvs.srv import SetBool
from visualization_msgs.msg import Marker, MarkerArray

from carrito import estaciones, resultados
from carrito.comun import QOS_FIJO, Navegador, color, marca
from carrito.fronteras import Rejilla, buscar_fronteras

LUZ = {'ESPERANDO': (0.6, 0.6, 0.65), 'EXPLORANDO': (0.05, 0.85, 0.95), 'EN PAUSA': (1.0, 0.75, 0.1),
       'VOLVIENDO': (1.0, 0.45, 0.05), 'TERMINADO': (0.15, 0.85, 0.35)}


class Explorador(Node):
    def __init__(self):
        super().__init__('explorador')
        p = self.declare_parameter
        self.carpeta = os.path.expanduser(p('resultados', '~/carrito_ws/resultados').value)
        self.mundo = p('mundo', '').value
        self.radio = p('radio', 0.24).value
        self.tamano_min = p('tamano_min', 0.45).value
        self.n_estaciones = p('estaciones', 6).value
        self.sin_avance = p('segundos_sin_avance', 12.0).value
        self.encendido = p('iniciar', True).value

        self.nav = Navegador(self)
        self.estado, self.rejilla, self.base = 'ESPERANDO', None, None
        self.fronteras, self.objetivo = [], None
        self.descartadas, self.fallos, self.reintentado = [], 0, False
        self.camino, self.metros, self.historia = [], 0.0, []
        self.t0 = self.t_meta = self.t_avance = self.t_explorado = 0.0
        self.pose_avance, self.vacias, self.intentos_base = None, 0, 0
        self.metas = 0

        self.create_subscription(OccupancyGrid, '/map', self.al_mapa, QOS_FIJO)
        self.pub_marcas = self.create_publisher(MarkerArray, '/explorador/marcas', QOS_FIJO)
        self.pub_camino = self.create_publisher(Path, '/explorador/camino', QOS_FIJO)
        self.pub_estado = self.create_publisher(String, '/explorador/estado', QOS_FIJO)
        self.pub_lista = self.create_publisher(String, '/exploracion/lista', QOS_FIJO)
        self.create_service(SetBool, '/explorador/activar', self.al_activar)
        self.create_timer(0.1, self.seguir)
        self.create_timer(1.0, self.ciclo)
        self.get_logger().info('Esperando mapa, posición y Nav2...')

    # --- entradas -----------------------------------------------------------
    def ahora(self):
        return self.get_clock().now().nanoseconds * 1e-9

    def al_mapa(self, m):
        i = m.info
        self.rejilla = Rejilla(np.array(m.data, np.int8).reshape(i.height, i.width),
                               i.resolution, i.origin.position.x, i.origin.position.y)

    def al_activar(self, pedido, respuesta):
        self.encendido = pedido.data
        if self.estado == 'EXPLORANDO' and not self.encendido:
            self.nav.cancelar()
            self.objetivo = None
            self.cambiar('EN PAUSA')
        elif self.estado == 'EN PAUSA' and self.encendido:
            self.cambiar('EXPLORANDO')
        respuesta.success, respuesta.message = True, self.estado
        return respuesta

    def cambiar(self, estado):
        if estado != self.estado:
            self.estado = estado
            self.get_logger().info(f'--- {estado} ---')

    def seguir(self):
        """Anota el recorrido (cada 5 cm)."""
        if self.estado in ('ESPERANDO', 'TERMINADO'):
            return
        pose = self.nav.pose()
        if pose is None:
            return
        paso = math.dist(pose[:2], self.camino[-1][:2]) if self.camino else 1.0
        if paso > 0.05:
            if self.camino:
                self.metros += paso
            self.camino.append(pose)

    # --- cerebro ------------------------------------------------------------
    def ciclo(self):
        pose = self.nav.pose()
        if self.estado == 'ESPERANDO':
            if self.encendido and pose and self.rejilla is not None and self.nav.listo():
                self.base, self.t0 = pose, self.ahora()
                self.cambiar('EXPLORANDO')
            self.publicar(pose)
            return
        if self.estado == 'EXPLORANDO' and pose:
            self.explorar(pose)
        if self.estado in ('EXPLORANDO', 'VOLVIENDO') and pose:
            celdas = [self.rejilla.metros(*c) for f in self.fronteras for c in f.celdas[::2]]
            self.historia.append((self.rejilla, len(self.camino), pose, celdas,
                                  self.ahora() - self.t0, self.metros))
        self.publicar(pose)

    def explorar(self, pose):
        self.fronteras = buscar_fronteras(self.rejilla, pose[:2], radio=self.radio,
                                          tamano_min=self.tamano_min, descartadas=self.descartadas,
                                          holgura_meta=self.radio + (0.02 if self.reintentado else 0.08),
                                          meta_segura=not self.reintentado)
        if not self.fronteras:
            self.sin_fronteras()
            return
        self.vacias = 0
        ahora = self.ahora()

        if self.objetivo is not None and self.nav.activa:
            if self.pose_avance is None or math.dist(pose[:2], self.pose_avance[:2]) > 0.25:
                self.pose_avance, self.t_avance = pose, ahora
            if ahora - self.t_avance > self.sin_avance:
                self.get_logger().warn('Sin avanzar: descarto esta frontera')
                self.descartadas.append((self.objetivo.centro, self.objetivo.meta))
                self.nav.cancelar()
                self.objetivo = None
                return
            misma = [f for f in self.fronteras if math.dist(f.centro, self.objetivo.centro) < 1.0]
            mejor = self.fronteras[0]
            if misma and (ahora - self.t_meta < 3.0 or mejor.puntaje < 1.6 * misma[0].puntaje):
                # Sigue siendo buena. Si la frontera se alejo, mover la meta con ella.
                if math.dist(misma[0].meta, self.objetivo.meta) > 0.6 and ahora - self.t_meta > 2.0:
                    self.mandar(misma[0], pose)
                return
        self.mandar(self.fronteras[0], pose)

    def mandar(self, f, pose):
        giro = math.atan2(f.meta[1] - pose[1], f.meta[0] - pose[0])
        self.objetivo, self.t_meta = f, self.ahora()
        self.pose_avance, self.t_avance = pose, self.t_meta
        self.metas += 1
        self.get_logger().info(f'Frontera de {f.tamano:.1f} m a {f.distancia:.1f} m '
                               f'({len(self.fronteras)} por ver, {self.rejilla.area_libre:.0f} m²)')

        def fin(ok):
            # Llegar y que la frontera siga ahi, o fallar: no insistir con ella
            if not ok:
                self.fallos += 1
                self.get_logger().warn('Nav2 no pudo llegar: descarto esta frontera')
                self.descartadas.append((f.centro, f.meta))
            else:
                self.una_vez(2.5, lambda: self.revisar(f))
            self.objetivo = None
        self.nav.ir(*f.meta, giro, fin)

    def una_vez(self, s, accion):
        def disparo():
            t.cancel()
            self.destroy_timer(t)
            accion()
        t = self.create_timer(s, disparo)

    def revisar(self, f):
        """Tras llegar: si la frontera sigue igual, el LiDAR no puede verla mejor desde ahi."""
        if any(math.dist(g.centro, f.centro) < 0.3 for g in self.fronteras):
            self.get_logger().info('Desde aquí no se ve más: dejo esta frontera para el final')
            self.descartadas.append((f.centro, f.meta))

    def sin_fronteras(self):
        # Esperar un mapa nuevo antes de creerlo: SLAM publica cada 2 s
        self.vacias += 1
        if self.vacias < 5:
            return
        if self.descartadas and not self.reintentado:
            self.get_logger().info('Repaso una vez las fronteras descartadas')
            self.descartadas, self.reintentado, self.vacias = [], True, 0
            return
        self.nav.cancelar()
        self.objetivo = None
        self.t_explorado = self.ahora()
        self.cambiar('VOLVIENDO')
        self.volver()

    def volver(self):
        self.intentos_base += 1

        def fin(ok):
            if not ok and self.intentos_base < 3:
                self.volver()
            else:
                self.terminar(ok)
        self.nav.ir(*self.base, fin)

    # --- final --------------------------------------------------------------
    def terminar(self, en_base):
        pose = self.nav.pose() or self.base
        self.fronteras = []
        self.historia.append((self.rejilla, len(self.camino), pose, [], self.ahora() - self.t0, self.metros))
        self.cambiar('TERMINADO')
        self.publicar(pose)
        nombre = time.strftime('%Y-%m-%d_%H-%M-%S') + (f'_{self.mundo}' if self.mundo else '')
        carpeta = os.path.join(self.carpeta, nombre)
        os.makedirs(carpeta, exist_ok=True)
        r = self.rejilla
        resultados.guardar_mapa(r, carpeta)
        ruta, vuelta = estaciones.crear_ruta(r, self.base[:2], cuantas=self.n_estaciones, radio=self.radio)
        estaciones.guardar(ruta, os.path.join(carpeta, 'estaciones.yaml'))
        resultados.resumen(
            os.path.join(carpeta, 'resumen.json'), mundo=self.mundo, area_m2=round(r.area_libre, 1),
            segundos_explorando=round(self.t_explorado - self.t0, 1),
            segundos_total=round(self.ahora() - self.t0, 1), recorrido_m=round(self.metros, 1),
            metas_enviadas=self.metas, metas_fallidas=self.fallos,
            fronteras_descartadas=len(self.descartadas), volvio_a_la_base=en_base,
            distancia_a_la_base_m=round(math.dist(pose[:2], self.base[:2]), 3),
            estaciones=len(ruta), vuelta_de_patrulla_m=round(vuelta, 1))
        # Ya se puede patrullar mientras se arma el video
        self.pub_lista.publish(String(data=carpeta))
        try:
            lienzo = resultados.Lienzo(r)
            tramos = [estaciones.camino(r, (a['x'], a['y']), (b['x'], b['y']), radio=self.radio)
                      for a, b in zip(ruta, ruta[1:] + ruta[:1])]
            resultados.imagen_ruta(lienzo, r, self.camino, ruta, vuelta, tramos).save(
                os.path.join(carpeta, 'ruta.png'))
            historia = [(h[0], self.camino[:h[1]]) + h[2:] for h in self.historia]
            resultados.cuadro(lienzo, *historia[-1], titulo='Mapa\ncompleto').save(
                os.path.join(carpeta, 'recorrido.png'))
            resultados.video(lienzo, historia, os.path.join(carpeta, 'exploracion.mp4'))
        except Exception as e:                       # el mapa ya esta a salvo
            self.get_logger().error(f'No pude crear las imágenes o el video: {e}')
        self.get_logger().info(f'Resultados en {carpeta}')

    # --- salidas ------------------------------------------------------------
    def publicar(self, pose):
        t = self.ahora() - self.t0 if self.t0 else 0.0
        area = self.rejilla.area_libre if self.rejilla is not None else 0.0
        self.pub_estado.publish(String(data=json.dumps(dict(
            estado=self.estado, segundos=round(t, 1), area_m2=round(area, 1), recorrido_m=round(self.metros, 1),
            fronteras=len(self.fronteras), descartadas=len(self.descartadas)), ensure_ascii=False)))

        arr = MarkerArray(markers=[Marker(action=Marker.DELETEALL)])
        maximo = max((f.puntaje for f in self.fronteras), default=1.0)
        for i, f in enumerate(self.fronteras):
            k = f.puntaje / maximo                   # de azul (peor) a verde (mejor)
            m = marca(self, 'fronteras', i, Marker.CUBE_LIST, (0, 0, 0), (0.07, 0.07, 0.05),
                      color(0.1, 0.35 + 0.6 * k, 1.0 - 0.7 * k),
                      puntos=[(*self.rejilla.metros(*c), 0.04) for c in f.celdas])
            arr.markers.append(m)
        if self.objetivo is not None:
            arr.markers.append(marca(self, 'meta', 0, Marker.CYLINDER, (*self.objetivo.meta, 0.02),
                                     (0.45, 0.45, 0.03), color(1.0, 0.45, 0.05, 0.85)))
        if pose:
            luz = color(*LUZ[self.estado], 0.9)
            aro = [(0.33 * math.cos(a), 0.33 * math.sin(a), 0.0) for a in np.linspace(0, 2 * math.pi, 41)]
            arr.markers.append(marca(self, 'luz', 0, Marker.LINE_STRIP, (0, 0, 0.03), (0.035, 0, 0), luz,
                                     marco='base_footprint', puntos=aro))
            texto = f'{self.estado}\n{area:.0f} m2 | {resultados.reloj(t)} | {self.metros:.0f} m'
            arr.markers.append(marca(self, 'texto', 0, Marker.TEXT_VIEW_FACING, (0, 0, 0.95), (0, 0, 0.24),
                                     color(1, 1, 1), marco='base_footprint', texto=texto))
        self.pub_marcas.publish(arr)

        if self.camino:
            camino = Path()
            camino.header.frame_id = 'map'
            camino.header.stamp = self.get_clock().now().to_msg()
            for x, y, _ in self.camino:
                ps = PoseStamped(header=camino.header)
                ps.pose.position.x, ps.pose.position.y, ps.pose.position.z = x, y, 0.02
                ps.pose.orientation.w = 1.0
                camino.poses.append(ps)
            self.pub_camino.publish(camino)


def main():
    rclpy.init()
    nodo = Explorador()
    try:
        rclpy.spin(nodo)
    except (KeyboardInterrupt, rclpy.executors.ExternalShutdownException):
        pass
    finally:
        nodo.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
