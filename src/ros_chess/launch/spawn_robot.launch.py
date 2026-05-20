import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    IncludeLaunchDescription,
    RegisterEventHandler,
    TimerAction,
)
from launch.event_handlers import OnProcessExit
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, Command
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    pkg_ros_chess = get_package_share_directory('ros_chess')

    # ── Arguments ─────────────────────────────────────────────────────
    default_model_path = os.path.join(pkg_ros_chess, 'urdf', 'chess_robot.xacro')
    model_arg = DeclareLaunchArgument('model', default_value=default_model_path)

    default_rviz_path = os.path.join(pkg_ros_chess, 'rviz', 'chess_world.rviz')
    rviz_arg = DeclareLaunchArgument('rvizconfig', default_value=default_rviz_path)

    x_arg = DeclareLaunchArgument('x', default_value='1.2')
    y_arg = DeclareLaunchArgument('y', default_value='0.0')
    z_arg = DeclareLaunchArgument('z', default_value='0.025')
    roll_arg = DeclareLaunchArgument('roll', default_value='0.0')
    pitch_arg = DeclareLaunchArgument('pitch', default_value='0.0')
    yaw_arg = DeclareLaunchArgument('yaw', default_value='3.141592654')

    # ── Gazebo world ──────────────────────────────────────────────────
    world_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(pkg_ros_chess, 'launch', 'world.launch.py')
        )
    )

    # ── Robot description ─────────────────────────────────────────────
    robot_description_content = ParameterValue(
        Command(['xacro ', LaunchConfiguration('model')]),
        value_type=str
    )

    robot_state_publisher_node = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        name='robot_state_publisher',
        output='screen',
        parameters=[{
            'robot_description': robot_description_content,
            'use_sim_time': True,
        }]
    )

    # ── Spawn robot in Gazebo Harmonic ────────────────────────────────
    # For ros_gz_sim (Jazzy + Harmonic), 'create' reads from the
    # /robot_description topic by default when you pass -topic.
    # This avoids the shell-quoting issues with -string and large URDF
    # blobs, and ensures the xacro is only processed once.
    spawn_entity_node = Node(
        package='ros_gz_sim',
        executable='create',
        name='urdf_spawner',
        output='screen',
        arguments=[
            '-name', 'chess_bot',
            '-topic', 'robot_description',
            '-x', LaunchConfiguration('x'),
            '-y', LaunchConfiguration('y'),
            '-z', LaunchConfiguration('z'),
            '-R', LaunchConfiguration('roll'),
            '-P', LaunchConfiguration('pitch'),
            '-Y', LaunchConfiguration('yaw'),
        ],
        parameters=[{'use_sim_time': True}],
    )

    # ── Controller spawners (sequenced!) ──────────────────────────────
    # The joint_state_broadcaster MUST start after the robot is spawned
    # and the gz_ros2_control plugin is loaded. We use OnProcessExit on
    # the spawner node to ensure ordering.

    joint_state_broadcaster_spawner = Node(
        package='controller_manager',
        executable='spawner',
        arguments=[
            'joint_state_broadcaster',
            '--controller-manager', '/controller_manager',
        ],
        output='screen',
        parameters=[{'use_sim_time': True}],
    )

    # Arm controller starts after joint_state_broadcaster is up
    arm_controller_spawner = Node(
        package='controller_manager',
        executable='spawner',
        arguments=[
            'arm_controller',
            '--controller-manager', '/controller_manager',
        ],
        output='screen',
        parameters=[{'use_sim_time': True}],
    )

    # ── Sequencing via event handlers ─────────────────────────────────
    # 1. After spawn_entity exits → start joint_state_broadcaster
    start_jsb_after_spawn = RegisterEventHandler(
        OnProcessExit(
            target_action=spawn_entity_node,
            on_exit=[joint_state_broadcaster_spawner],
        )
    )

    # 2. After joint_state_broadcaster exits (finishes configuring) →
    #    start arm_controller
    start_arm_after_jsb = RegisterEventHandler(
        OnProcessExit(
            target_action=joint_state_broadcaster_spawner,
            on_exit=[arm_controller_spawner],
        )
    )

    # ── RViz (delayed slightly so TF data is flowing) ─────────────────
    rviz_node = TimerAction(
        period=3.0,
        actions=[
            Node(
                package='rviz2',
                executable='rviz2',
                name='rviz2',
                arguments=['-d', LaunchConfiguration('rvizconfig')],
                output='screen',
                parameters=[{'use_sim_time': True}],
            )
        ],
    )

    return LaunchDescription([
        # Arguments
        model_arg,
        rviz_arg,
        x_arg, y_arg, z_arg,
        roll_arg, pitch_arg, yaw_arg,

        # Launch Gazebo world
        world_launch,

        # Robot description publisher (must be up before spawner)
        robot_state_publisher_node,

        # Spawn robot into Gazebo
        spawn_entity_node,

        # Sequenced controller bringup
        start_jsb_after_spawn,
        start_arm_after_jsb,

        # RViz
        rviz_node,
    ])