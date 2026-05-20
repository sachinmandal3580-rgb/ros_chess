"""Launch Stockfish engine node."""
from launch import LaunchDescription
from launch_ros.actions import Node
from launch.substitutions import PathJoinSubstitution
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    config = PathJoinSubstitution([
        FindPackageShare('chess_stockfish'), 'config', 'stockfish_params.yaml'
    ])

    return LaunchDescription([
        Node(
            package='chess_stockfish',
            executable='stockfish_node',
            name='stockfish_node',
            parameters=[config],
            output='screen',
        ),
    ])
