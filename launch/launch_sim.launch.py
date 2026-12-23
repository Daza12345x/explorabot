"""Gazebo + carrito + controladores + EKF.

  ros2 launch carrito launch_sim.launch.py mundo:=laboratorio
  ros2 launch carrito launch_sim.launch.py mundo:=almacen gui:=false
  ros2 launch carrito launch_sim.launch.py mundo:=/ruta/a/otro.world
"""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (DeclareLaunchArgument, IncludeLaunchDescription, OpaqueFunction,
                            SetEnvironmentVariable)
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

PKG = get_package_share_directory('carrito')

# Donde aparece el carrito en cada mundo: x, y, giro
INICIO = {'laboratorio': ('-4.0', '0.0', '0.0'), 'almacen': ('0.0', '0.0', '0.0')}


def incluir(paquete, archivo, args=None, **kw):
    ruta = os.path.join(get_package_share_directory(paquete), 'launch', archivo)
    return IncludeLaunchDescription(PythonLaunchDescriptionSource(ruta),
                                    launch_arguments=(args or {}).items(), **kw)


def gazebo(context):
    mundo = LaunchConfiguration('mundo').perform(context)
    ruta = mundo if os.path.isabs(mundo) else os.path.join(PKG, 'worlds', mundo + '.world')
    if not os.path.isfile(ruta):
        raise RuntimeError(f'No existe el mundo: {ruta}')
    x, y, giro = INICIO.get(mundo, ('0.0', '0.0', '0.0'))
    return [
        incluir('gazebo_ros', 'gzserver.launch.py', {
            'world': ruta,
            'params_file': os.path.join(PKG, 'config', 'gazebo_params.yaml')}),
        Node(package='gazebo_ros', executable='spawn_entity.py', output='screen',
             arguments=['-topic', 'robot_description', '-entity', 'carrito', '-timeout', '120',
                        '-x', x, '-y', y, '-z', '0.01', '-Y', giro]),
    ]


def spawner(nombre):
    return Node(package='controller_manager', executable='spawner', output='screen',
                arguments=[nombre, '--controller-manager-timeout', '120'])


def generate_launch_description():
    modelos = os.path.join(PKG, 'models')
    previos = os.environ.get('GAZEBO_MODEL_PATH', '')
    return LaunchDescription([
        DeclareLaunchArgument('mundo', default_value='almacen',
                              description='laboratorio, almacen o la ruta de un .world'),
        DeclareLaunchArgument('gui', default_value='true', description='Abrir la ventana de Gazebo'),
        SetEnvironmentVariable('GAZEBO_MODEL_PATH', modelos + (':' + previos if previos else '')),
        # Sin esto Gazebo intenta bajar modelos de internet y tarda en arrancar
        SetEnvironmentVariable('GAZEBO_MODEL_DATABASE_URI', ''),

        incluir('carrito', 'rsp.launch.py',
                {'use_sim_time': 'true', 'use_ros2_control': 'true', 'sim_mode': 'true'}),
        OpaqueFunction(function=gazebo),
        incluir('gazebo_ros', 'gzclient.launch.py', condition=IfCondition(LaunchConfiguration('gui'))),

        spawner('diff_cont'),
        spawner('joint_broad'),
        # /cmd_vel (Nav2 o teclado) -> controlador de las ruedas
        Node(package='carrito', executable='cmd_vel_bridge.py', output='screen'),
        # Odometria de ruedas + IMU -> TF odom -> base_footprint
        Node(package='robot_localization', executable='ekf_node', name='ekf_filter_node',
             output='screen', parameters=[os.path.join(PKG, 'config', 'ekf.yaml')]),
    ])
