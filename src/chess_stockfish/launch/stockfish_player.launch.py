"""Launch Stockfish player node with configurable side and skill."""
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument('side', default_value='b',
                              description='Side to play: "w" or "b"'),
        DeclareLaunchArgument('skill_level', default_value='20',
                              description='Stockfish skill level 0-20'),
        DeclareLaunchArgument('depth', default_value='20',
                              description='Search depth'),
        Node(
            package='chess_stockfish',
            executable='stockfish_player',
            name='stockfish_player',
            parameters=[{
                'side': LaunchConfiguration('side'),
                'skill_level': LaunchConfiguration('skill_level'),
                'depth': LaunchConfiguration('depth'),
            }],
            output='screen',
        ),
    ])
