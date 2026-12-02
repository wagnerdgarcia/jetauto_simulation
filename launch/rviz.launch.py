"""Display the simulated robot and sensors without a navigation dependency."""
from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    """Use the JetAuto RViz configuration and simulation time."""
    share = Path(get_package_share_directory('jetauto_simulation'))
    return LaunchDescription([
        DeclareLaunchArgument('rviz_config', default_value=str(share / 'rviz/view.rviz')),
        Node(package='rviz2', executable='rviz2', output='screen',
             arguments=['-d', LaunchConfiguration('rviz_config')],
             parameters=[{'use_sim_time': True}]),
    ])
