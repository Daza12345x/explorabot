#!/usr/bin/env python3
"""Enciende Nav2 cuando ya se ven todos sus nodos y hay sensores.

El arranque automatico de Nav2 Humble pide a sus nodos que se configuren apenas aparecen. Si el equipo esta
cargado se pierde una respuesta y su gestor la espera para siempre: el carrito no se mueve. Aqui se arranca con
autostart:=false y se da la orden cuando todo esta listo.
"""
import sys
import time

import rclpy
from nav2_msgs.srv import ManageLifecycleNodes
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import LaserScan
from tf2_ros import Buffer, TransformListener

NODOS = {
    'lifecycle_manager_localization': ['map_server', 'amcl'],
    'lifecycle_manager_navigation': ['controller_server', 'smoother_server', 'planner_server', 'behavior_server',
                                     'bt_navigator', 'waypoint_follower', 'velocity_smoother'],
}


class Activador(Node):
    def __init__(self):
        super().__init__('activar_nav2')
        self.gestores = self.declare_parameter('gestores', ['lifecycle_manager_navigation']).value
        self.scan = False
        self.create_subscription(LaserScan, '/scan', self.al_scan, qos_profile_sensor_data)
        self.tf = Buffer()
        self._oyente = TransformListener(self.tf, self)

    def al_scan(self, _):
        self.scan = True

    def esperar(self, condicion, segundos, que):
        fin = time.monotonic() + segundos
        while rclpy.ok() and time.monotonic() < fin:
            rclpy.spin_once(self, timeout_sec=0.1)
            if condicion():
                return True
        self.get_logger().error(f'Se acabó el tiempo esperando {que}')
        return False

    def visibles(self, gestor):
        servicios = {n for n, _ in self.get_service_names_and_types()}
        return all(f'/{n}/change_state' in servicios for n in NODOS[gestor])

    def correr(self):
        if not self.esperar(lambda: self.scan and self.tf.can_transform('odom', 'base_footprint', rclpy.time.Time()),
                            90, 'el LiDAR y la odometría'):
            return False
        for gestor in self.gestores:
            cliente = self.create_client(ManageLifecycleNodes, f'/{gestor}/manage_nodes')
            if not self.esperar(lambda: cliente.service_is_ready() and self.visibles(gestor), 60, gestor):
                return False
            # Verlos desde aqui no asegura que el gestor ya los vea: dar un margen
            fin = time.monotonic() + 1.5
            while time.monotonic() < fin:
                rclpy.spin_once(self, timeout_sec=0.1)
            futuro = cliente.call_async(ManageLifecycleNodes.Request(command=ManageLifecycleNodes.Request.STARTUP))
            if not self.esperar(futuro.done, 60, f'la respuesta de {gestor}'):
                return False
            if not futuro.result().success:
                self.get_logger().error(f'{gestor} no pudo encender sus nodos')
                return False
        self.get_logger().info('Nav2 encendido')
        return True


def main():
    rclpy.init()
    nodo = Activador()
    try:
        ok = nodo.correr()
        if not ok:
            nodo.get_logger().error('El carrito no podrá moverse. Cierra con Ctrl+C y vuelve a arrancar.')
    except (KeyboardInterrupt, rclpy.executors.ExternalShutdownException):
        ok = True
    finally:
        nodo.destroy_node()
        rclpy.try_shutdown()
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
