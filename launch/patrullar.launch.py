"""Patrulla sobre un mapa ya guardado: Gazebo, AMCL, Nav2 y RViz, sin explorar.

  ros2 launch carrito patrullar.launch.py carpeta:=/home/.../resultados/2026-..._almacen mundo:=almacen
"""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue

PKG = get_package_share_directory('carrito')


def incluir(paquete, archivo, args):
    ruta = os.path.join(get_package_share_directory(paquete), 'launch', archivo)
    return IncludeLaunchDescription(PythonLaunchDescriptionSource(ruta), launch_arguments=args.items())


def generate_launch_description():
    L = LaunchConfiguration
    return LaunchDescription([
        DeclareLaunchArgument('carpeta', description='Carpeta de resultados con mapa.yaml y estaciones.yaml'),
        DeclareLaunchArgument('mundo', default_value='almacen', description='El mundo donde se hizo ese mapa'),
        DeclareLaunchArgument('gui', default_value='true'),
        DeclareLaunchArgument('rviz', default_value='true'),
        DeclareLaunchArgument('iniciar', default_value='true', description='Empezar la ronda sola'),
        DeclareLaunchArgument('vueltas', default_value='1'),

        incluir('carrito', 'launch_sim.launch.py', {'mundo': L('mundo'), 'gui': L('gui')}),
        # El carrito aparece donde empezo a explorar, que es el (0, 0) del mapa
        incluir('nav2_bringup', 'localization_launch.py', {
            'use_sim_time': 'true', 'autostart': 'false', 'map': [L('carpeta'), '/mapa.yaml'],
            'params_file': os.path.join(PKG, 'config', 'nav2_params.yaml')}),
        incluir('nav2_bringup', 'navigation_launch.py', {
            'use_sim_time': 'true', 'autostart': 'false',
            'params_file': os.path.join(PKG, 'config', 'nav2_explorar.yaml')}),
        Node(package='carrito', executable='activar_nav2.py', output='screen', parameters=[{
            'gestores': ['lifecycle_manager_localization', 'lifecycle_manager_navigation']}]),
        Node(package='carrito', executable='patrulla.py', output='screen', parameters=[{
            'use_sim_time': True, 'estaciones': ParameterValue([L('carpeta'), '/estaciones.yaml'], value_type=str),
            'iniciar': ParameterValue(L('iniciar'), value_type=bool),
            'vueltas': ParameterValue(L('vueltas'), value_type=int)}]),
        Node(package='rviz2', executable='rviz2', output='log', condition=IfCondition(L('rviz')),
             arguments=['-d', os.path.join(PKG, 'config', 'explorar.rviz')], parameters=[{'use_sim_time': True}]),
    ])
