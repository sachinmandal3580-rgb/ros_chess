"""Launch chess vision and board tracker nodes."""
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch.conditions import IfCondition
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    config = PathJoinSubstitution([
        FindPackageShare('chess_vision'), 'config', 'vision_params.yaml'
    ])

    return LaunchDescription([
        DeclareLaunchArgument('use_tracker', default_value='true',
                              description='Also launch board tracker'),

        Node(
            package='chess_vision',
            executable='vision_node',
            name='chess_vision_node',
            parameters=[config],
            output='screen',
        ),

        Node(
            package='chess_vision',
            executable='board_tracker',
            name='board_tracker_node',
            parameters=[config],
            output='screen',
            condition=IfCondition(LaunchConfiguration('use_tracker')),
        ),
    ])
