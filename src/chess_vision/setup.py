from setuptools import find_packages, setup

package_name = 'chess_vision'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        ('share/' + package_name + '/launch', [
            'launch/vision.launch.py',
        ]),
        ('share/' + package_name + '/config', [
            'config/vision_params.yaml',
        ]),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='user',
    maintainer_email='user@todo.todo',
    description='YOLOv8-based chess piece detection for ROS2 Jazzy',
    license='MIT',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'vision_node = chess_vision.vision_node:main',
            'board_tracker = chess_vision.board_tracker_node:main',
        ],
    },
)
