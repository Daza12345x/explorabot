"""Todo junto: Gazebo, SLAM, Nav2, explorador, patrulla y RViz.

  ros2 launch carrito explorar.launch.py mundo:=almacen
  ros2 launch carrito explorar.launch.py mundo:=laboratorio gui:=false rviz:=false
"""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PythonExpression
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue

PKG = get_package_share_directory('carrito')


def incluir(paquete, archivo, args):
    ruta = os.path.join(get_package_share_directory(paquete), 'launch', archivo)
    return IncludeLaunchDescription(PythonLaunchDescriptionSource(ruta), launch_arguments=args.items())


def generate_launch_description():
    L = LaunchConfiguration
    # Para la carpeta de resultados: 'almacen', o el nombre del archivo si es una ruta
    mundo = PythonExpression(["'", L('mundo'), "'.split('/')[-1].replace('.world', '')"])

    def si(nombre):
        return ParameterValue(L(nombre), value_type=bool)

    return LaunchDescription([
        DeclareLaunchArgument('mundo', default_value='almacen',
                              description='laboratorio, almacen o la ruta de un .world'),
        DeclareLaunchArgument('gui', default_value='true', description='Ventana de Gazebo'),
        DeclareLaunchArgument('rviz', default_value='true', description='Ventana de RViz'),
        DeclareLaunchArgument('iniciar', default_value='true', description='Explorar apenas todo este listo'),
        DeclareLaunchArgument('patrullar', default_value='true', description='Patrullar al terminar de explorar'),
        DeclareLaunchArgument('estaciones', default_value='6', description='Estaciones a crear, sin contar la base'),
        DeclareLaunchArgument('resultados', default_value='~/carrito_ws/resultados'),

        incluir('carrito', 'launch_sim.launch.py', {'mundo': L('mundo'), 'gui': L('gui')}),
        incluir('carrito', 'slam.launch.py', {'use_sim_time': 'true'}),
        incluir('nav2_bringup', 'navigation_launch.py', {
            'use_sim_time': 'true', 'autostart': 'false',
            'params_file': os.path.join(PKG, 'config', 'nav2_explorar.yaml')}),
        Node(package='carrito', executable='activar_nav2.py', output='screen'),
        Node(package='carrito', executable='explorador.py', output='screen', parameters=[{
            'use_sim_time': True, 'mundo': mundo, 'iniciar': si('iniciar'),
            'estaciones': ParameterValue(L('estaciones'), value_type=int), 'resultados': L('resultados')}]),
        Node(package='carrito', executable='patrulla.py', output='screen', parameters=[{
            'use_sim_time': True, 'iniciar': si('patrullar')}]),
        Node(package='rviz2', executable='rviz2', output='log', condition=IfCondition(L('rviz')),
             arguments=['-d', os.path.join(PKG, 'config', 'explorar.rviz')], parameters=[{'use_sim_time': True}]),
    ])
