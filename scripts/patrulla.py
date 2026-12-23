#!/usr/bin/env python3
"""Recorre las estaciones de un estaciones.yaml, o va a una por su nombre.

  /ir_a                std_msgs/String   nombre de una estacion
  /patrulla/iniciar    std_srvs/Trigger  empezar otra ronda
  /patrulla/parar      std_srvs/Trigger  detenerse
  /patrulla/estado     std_msgs/String   estado en JSON
  /patrulla/marcas     MarkerArray       estaciones para RViz

Sin el parametro `estaciones`, espera a que el explorador termine y usa las suyas.
"""
import json
import math
import os

import rclpy
from rclpy.node import Node
from std_msgs.msg import String
from std_srvs.srv import Trigger
from visualization_msgs.msg import Marker, MarkerArray

from carrito import estaciones, resultados
from carrito.comun import QOS_FIJO, Navegador, color, marca


class Patrulla(Node):
    def __init__(self):
        super().__init__('patrulla')
        p = self.declare_parameter
        archivo = p('estaciones', '').value
        self.iniciar_sola = p('iniciar', True).value
        self.vueltas = p('vueltas', 1).value
        self.pausa = p('pausa', 1.5).value

        self.nav = Navegador(self)
        self.ruta, self.carpeta = [], None
        self.estado = 'ESPERANDO'
        self.cola, self.actual, self.reintento, self.espera = [], None, False, 0.0
        self.visitas, self.t0, self.ronda = [], 0.0, False
        self.arranque = False

        self.pub_estado = self.create_publisher(String, '/patrulla/estado', QOS_FIJO)
        self.pub_marcas = self.create_publisher(MarkerArray, '/patrulla/marcas', QOS_FIJO)
        self.create_subscription(String, '/ir_a', self.al_ir, 10)
        self.create_service(Trigger, '/patrulla/iniciar', self.al_iniciar)
        self.create_service(Trigger, '/patrulla/parar', self.al_parar)
        if archivo:
            self.cargar(os.path.expanduser(archivo))
        else:
            self.create_subscription(String, '/exploracion/lista', self.al_explorar, QOS_FIJO)
            self.get_logger().info('Esperando a que termine la exploración...')
        self.create_timer(0.5, self.ciclo)

    def ahora(self):
        return self.get_clock().now().nanoseconds * 1e-9

    def cargar(self, archivo):
        self.ruta = estaciones.leer(archivo)
        self.carpeta = os.path.dirname(archivo)
        self.arranque = self.iniciar_sola
        self.get_logger().info('Estaciones: ' + ', '.join(e['nombre'] for e in self.ruta))

    def al_explorar(self, m):
        self.cargar(os.path.join(m.data, 'estaciones.yaml'))

    # --- ordenes ------------------------------------------------------------
    def empezar(self):
        # La ronda sale de la base y vuelve a ella
        self.cola = (self.ruta[1:] + self.ruta[:1]) * max(1, self.vueltas)
        self.visitas, self.t0, self.ronda = [], self.ahora(), True
        self.nav.cancelar()
        self.actual, self.reintento, self.espera, self.estado = None, False, 0.0, 'PATRULLANDO'
        self.get_logger().info('--- PATRULLANDO ---')

    def al_iniciar(self, _, r):
        if len(self.ruta) < 2 or not self.nav.listo():
            r.success, r.message = False, 'Aún no hay estaciones o Nav2 no está listo'
        else:
            self.empezar()
            r.success, r.message = True, f'{len(self.cola)} paradas'
        return r

    def al_parar(self, _, r):
        self.nav.cancelar()
        self.cola, self.actual, self.ronda, self.estado, self.arranque = [], None, False, 'DETENIDA', False
        r.success, r.message = True, 'Detenida'
        return r

    def al_ir(self, m):
        nombre = m.data.strip().lower()
        e = next((e for e in self.ruta if e['nombre'].lower() == nombre), None)
        if e is None:
            self.get_logger().warn(f'No conozco "{m.data}". Hay: ' + ', '.join(e['nombre'] for e in self.ruta))
            return
        self.nav.cancelar()
        self.cola, self.actual, self.reintento, self.ronda = [e], None, False, False
        self.visitas, self.arranque, self.espera, self.estado = [], False, 0.0, 'VIAJANDO'

    # --- cerebro ------------------------------------------------------------
    def ciclo(self):
        if self.arranque and len(self.ruta) > 1 and self.nav.listo() and self.nav.pose():
            self.arranque = False
            self.empezar()
        if self.estado in ('PATRULLANDO', 'VIAJANDO') and self.actual is None and self.ahora() >= self.espera:
            if self.cola:
                self.siguiente()
            else:
                self.acabar()
        self.publicar()

    def siguiente(self):
        e = self.actual = self.cola[0]
        pose = self.nav.pose()
        if pose is None:
            self.actual = None
            return
        giro = math.atan2(e['y'] - pose[1], e['x'] - pose[0]) if math.dist(pose[:2], (e['x'], e['y'])) > .3 else pose[2]
        self.get_logger().info(f"Voy a {e['nombre']}")
        t = self.ahora()

        def fin(ok):
            p = self.nav.pose() or pose
            error = math.dist(p[:2], (e['x'], e['y']))
            if not ok and not self.reintento:
                self.get_logger().warn(f"No llegué a {e['nombre']}, lo intento otra vez")
                self.reintento = True
            else:
                self.cola.pop(0)
                self.reintento = False
                self.visitas.append(dict(estacion=e['nombre'], llego=ok, segundos=round(self.ahora() - t, 1),
                                         error_m=round(error, 3)))
                (self.get_logger().info if ok else self.get_logger().error)(
                    f"{'Llegué' if ok else 'NO llegué'} a {e['nombre']} (a {error * 100:.0f} cm)")
            self.actual, self.espera = None, self.ahora() + self.pausa
        self.nav.ir(e['x'], e['y'], giro, fin)

    def acabar(self):
        bien = sum(v['llego'] for v in self.visitas)
        self.get_logger().info(f'--- LISTO: {bien} de {len(self.visitas)} estaciones ---')
        if self.ronda and self.carpeta:
            resultados.resumen(os.path.join(self.carpeta, 'patrulla.json'), visitadas=bien,
                               paradas=len(self.visitas), segundos=round(self.ahora() - self.t0, 1),
                               detalle=self.visitas)
        self.estado, self.ronda = 'LISTA', False

    def publicar(self):
        self.pub_estado.publish(String(data=json.dumps(dict(
            estado=self.estado, destino=self.actual['nombre'] if self.actual else None,
            faltan=len(self.cola), estaciones=[e['nombre'] for e in self.ruta]), ensure_ascii=False)))
        arr = MarkerArray(markers=[Marker(action=Marker.DELETEALL)])
        hechas = {v['estacion'] for v in self.visitas if v['llego']}
        for i, e in enumerate(self.ruta):
            destino = self.actual is not None and e['nombre'] == self.actual['nombre']
            c = color(1, .45, .05) if destino else color(.15, .8, .35) if e['nombre'] in hechas else color(.35, .45, .9)
            arr.markers.append(marca(self, 'discos', i, Marker.CYLINDER, (e['x'], e['y'], 0.015),
                                     (0.6, 0.6, 0.02) if destino else (0.45, 0.45, 0.02), c))
            arr.markers.append(marca(self, 'nombres', i, Marker.TEXT_VIEW_FACING, (e['x'], e['y'], 0.55),
                                     (0, 0, 0.32), color(1, 1, 1), texto=e['nombre']))
        if self.estado in ('PATRULLANDO', 'VIAJANDO') and self.actual:
            arr.markers.append(marca(self, 'texto', 0, Marker.TEXT_VIEW_FACING, (0, 0, 1.5), (0, 0, 0.24),
                                     color(1, .8, .4), marco='base_footprint', texto=f"Destino:{self.actual['nombre']}"))
        self.pub_marcas.publish(arr)


def main():
    rclpy.init()
    nodo = Patrulla()
    try:
        rclpy.spin(nodo)
    except (KeyboardInterrupt, rclpy.executors.ExternalShutdownException):
        pass
    finally:
        nodo.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
