import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription, SetEnvironmentVariable
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration

def generate_launch_description():
    # Find the ros_chess package share directory
    pkg_ros_chess = get_package_share_directory('ros_chess')
    
    # Environment variable setup: <env name="GAZEBO_MODEL_PATH" value="$(find ros_chess)/gazebo_models"/>
    models_path = os.path.join(pkg_ros_chess, 'gazebo_models')
    set_gazebo_model_path = SetEnvironmentVariable('GAZEBO_MODEL_PATH', models_path)

    # Arguments definition
    # Changed default path to point to chess_world.sdf
    default_world_path = os.path.join(pkg_ros_chess, 'worlds', 'chess_world.sdf')
    world_file_arg = DeclareLaunchArgument(
        'world_file',
        default_value=default_world_path,
        description='World file'
    )

    # <arg name="extra_gazebo_args" default="--verbose"/>
    extra_args_arg = DeclareLaunchArgument(
        'extra_gazebo_args',
        default_value='--verbose',
        description='Extra Gazebo arguments'
    )

    # Include Gazebo ROS: <include file="$(find gazebo_ros)/launch/empty_world.launch">
    pkg_gazebo_ros = get_package_share_directory('gazebo_ros')
    gazebo_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(pkg_gazebo_ros, 'launch', 'gazebo.launch.py')
        ),
        launch_arguments={
            'world': LaunchConfiguration('world_file'),
            'pause': 'true',
            'gui': 'true',
            'debug': 'false',
            'use_sim_time': 'true',
            'extra_gazebo_args': LaunchConfiguration('extra_gazebo_args')
        }.items()
    )

    return LaunchDescription([
        set_gazebo_model_path,
        world_file_arg,
        extra_args_arg,
        gazebo_launch
    ])