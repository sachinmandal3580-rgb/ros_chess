from setuptools import find_packages, setup

package_name = 'chess_stockfish'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        ('share/' + package_name + '/launch', [
            'launch/stockfish.launch.py',
            'launch/stockfish_player.launch.py',
        ]),
        ('share/' + package_name + '/config', [
            'config/stockfish_params.yaml',
        ]),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='user',
    maintainer_email='user@todo.todo',
    description='Stockfish chess engine wrapper for ROS2 Jazzy',
    license='MIT',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'stockfish_node = chess_stockfish.stockfish_node:main',
            'stockfish_player = chess_stockfish.stockfish_player_node:main',
        ],
    },
)
