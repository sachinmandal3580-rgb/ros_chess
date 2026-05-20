"""Launch the chess game manager node."""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from ament_index_python.packages import get_package_share_directory
import os


def generate_launch_description():
    pkg_dir = get_package_share_directory('chess_manager')

    return LaunchDescription([
        DeclareLaunchArgument(
            'human_side', default_value='w',
            description='Human player side: w or b'),
        DeclareLaunchArgument(
            'sim', default_value='true',
            description='Simulation mode'),
        DeclareLaunchArgument(
            'auto_execute', default_value='true',
            description='Auto-execute AI moves on arm'),

        Node(
            package='chess_manager',
            executable='manager_node',
            name='chess_manager',
            output='screen',
            parameters=[
                os.path.join(pkg_dir, 'config', 'manager_params.yaml'),
                {
                    'human_side': LaunchConfiguration('human_side'),
                    'sim': LaunchConfiguration('sim'),
                    'auto_execute': LaunchConfiguration('auto_execute'),
                },
            ],
        ),
    ])
