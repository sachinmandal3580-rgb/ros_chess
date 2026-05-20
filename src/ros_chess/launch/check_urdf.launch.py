import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration, Command
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue

def generate_launch_description():
    # Find package share directory
    pkg_ros_chess = get_package_share_directory('ros_chess')

    # Arguments definition
    # <arg name="model" default="$(find ros_chess)/urdf/chess_robot.xacro"/>
    default_model_path = os.path.join(pkg_ros_chess, 'urdf', 'chess_robot.xacro')
    model_arg = DeclareLaunchArgument('model', default_value=default_model_path)

    # <arg name="rvizconfig" default="$(find ros_chess)/rviz/chess_robot.rviz" />
    default_rviz_path = os.path.join(pkg_ros_chess, 'rviz', 'chess_robot.rviz')
    rviz_arg = DeclareLaunchArgument('rvizconfig', default_value=default_rviz_path)

    # Process Xacro to get robot_description
    robot_description_content = ParameterValue(
        Command(['xacro ', LaunchConfiguration('model')]),
        value_type=str
    )

    # <node name="joint_state_publisher_gui" pkg="joint_state_publisher_gui" type="joint_state_publisher_gui" />
    joint_state_publisher_gui_node = Node(
        package='joint_state_publisher_gui',
        executable='joint_state_publisher_gui',
        name='joint_state_publisher_gui',
        output='screen'
    )

    # <node name="robot_state_publisher" pkg="robot_state_publisher" type="robot_state_publisher" />
    robot_state_publisher_node = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        name='robot_state_publisher',
        output='screen',
        parameters=[{'robot_description': robot_description_content}]
    )

    # <node name="rviz" pkg="rviz" type="rviz" args="-d $(arg rvizconfig)" required="true" />
    rviz_node = Node(
        package='rviz2',  # Upgraded to RViz2 for ROS 2
        executable='rviz2',
        name='rviz2',
        arguments=['-d', LaunchConfiguration('rvizconfig')],
        output='screen'
    )

    return LaunchDescription([
        model_arg,
        rviz_arg,
        joint_state_publisher_gui_node,
        robot_state_publisher_node,
        rviz_node
    ])