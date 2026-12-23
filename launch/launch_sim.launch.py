import os

from ament_index_python.packages import get_package_share_directory


from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource

from launch_ros.actions import Node
from launch.substitutions import LaunchConfiguration



def generate_launch_description():


    # Include the robot_state_publisher launch file, provided by our own package. Force sim time to be enabled
    # !!! MAKE SURE YOU SET THE PACKAGE NAME CORRECTLY !!!

    package_name='carrito' #<--- CHANGE ME

    use_ros2_control = LaunchConfiguration('use_ros2_control')

    gazebo_params_file = os.path.join(
        get_package_share_directory(package_name),'config','gazebo_params.yaml')

    # Sim siempre: use_sim_time true + sim_mode true (hardware real desactivado)
    rsp = IncludeLaunchDescription(
                PythonLaunchDescriptionSource([os.path.join(
                    get_package_share_directory(package_name),'launch','rsp.launch.py'
                )]), launch_arguments={'use_sim_time': 'true', 'use_ros2_control': use_ros2_control, 'sim_mode': 'true'}.items()
    )

    # Select the world file to load: absolute path or name relative to GAZEBO_RESOURCE_PATH
    world_arg = DeclareLaunchArgument(
        'world',
        default_value='/opt/ros/humble/share/gazebo_ros/worlds/empty.world',
        description='World file to load in gazebo (absolute path or relative to GAZEBO_RESOURCE_PATH)'
    )

    use_ros2_control_arg = DeclareLaunchArgument(
        'use_ros2_control',
        default_value='true',
        description='Use ros2_control if true, gazebo classic diff_drive if false'
    )

    # Include the Gazebo server launch file, provided by the gazebo_ros package (supports the world argument)
    # extra_gazebo_args passes gazebo_params.yaml (publish_rate 400Hz) to fix slow /clock
    gazebo_server = IncludeLaunchDescription(
                PythonLaunchDescriptionSource([os.path.join(
                    get_package_share_directory('gazebo_ros'), 'launch', 'gzserver.launch.py')]),
                launch_arguments={
                    'world': LaunchConfiguration('world'),
                    'extra_gazebo_args': '--ros-args --params-file ' + gazebo_params_file,
                }.items(),
             )

    # Include the Gazebo client (GUI) launch file, provided by the gazebo_ros package
    gazebo_client = IncludeLaunchDescription(
                PythonLaunchDescriptionSource([os.path.join(
                    get_package_share_directory('gazebo_ros'), 'launch', 'gzclient.launch.py')]),
             )

    # Run the spawner node from the gazebo_ros package. The entity name doesn't really matter if you only have a single robot.
    spawn_entity = Node(package='gazebo_ros', executable='spawn_entity.py',
                        arguments=['-topic', 'robot_description',
                                   '-entity', 'carrito'],
                        output='screen')

    # Activate the ros2_control controllers (configure + activate) for the robot
    # Only needed when use_ros2_control=true (classic gazebo plugin has no controllers)
    diff_drive_spawner = Node(
        package='controller_manager',
        executable="spawner",
        arguments=["diff_cont", "--controller-manager-timeout", "30"],
        output='screen',
        condition=IfCondition(use_ros2_control),
    )
    joint_broad_spawner = Node(
        package='controller_manager',
        executable="spawner",
        arguments=["joint_broad", "--controller-manager-timeout", "30"],
        output='screen',
        condition=IfCondition(use_ros2_control),
    )

    # Bridge so that the standard teleop command (ros2 run teleop_twist_keyboard)
    # publishing on /cmd_vel can drive the robot (controller listens on
    # /diff_cont/cmd_vel_unstamped)
    # Only needed with ros2_control; classic plugin listens directly on /cmd_vel
    cmd_vel_bridge = Node(
        package='carrito',
        executable='cmd_vel_bridge.py',
        output='screen',
        condition=IfCondition(use_ros2_control),
    )

    # Launch them all!
    return LaunchDescription([
        world_arg,
        use_ros2_control_arg,
        rsp,
        gazebo_server,
        gazebo_client,
        spawn_entity,
        cmd_vel_bridge,
        diff_drive_spawner,
        joint_broad_spawner,
    ])
