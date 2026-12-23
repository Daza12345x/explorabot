"""Procesa el xacro del carrito y arranca robot_state_publisher."""
import os
import re

import xacro
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def nodo_rsp(context):
    def valor(nombre):
        return LaunchConfiguration(nombre).perform(context)

    archivo = os.path.join(get_package_share_directory('carrito'), 'description', 'robot.urdf.xacro')
    urdf = xacro.process_file(archivo, mappings={
        'use_ros2_control': valor('use_ros2_control'),
        'sim_mode': valor('sim_mode')}).toxml()
    # gazebo_ros2_control no arranca si algun comentario del URDF contiene ':'
    urdf = re.sub(r'<!--.*?-->', '', urdf, flags=re.S)

    return [Node(package='robot_state_publisher', executable='robot_state_publisher', output='screen',
                 parameters=[{'robot_description': urdf,
                              'use_sim_time': valor('use_sim_time') == 'true'}])]


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument('use_sim_time', default_value='false', description='Usar el reloj de Gazebo'),
        DeclareLaunchArgument('use_ros2_control', default_value='true',
                              description='ros2_control si es true, plugin diff_drive clasico si es false'),
        DeclareLaunchArgument('sim_mode', default_value='true',
                              description='Simulacion si es true, hardware real si es false'),
        OpaqueFunction(function=nodo_rsp),
    ])
