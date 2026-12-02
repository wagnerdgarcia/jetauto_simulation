"""Publish the JetAuto URDF and TF; wheel states come from ros2_control."""
from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
import xacro


def publish_description(context):
    """Expand Xacro without shell interpolation of paths or poses."""
    share = Path(get_package_share_directory('jetauto_simulation'))
    names = ('controllers_file', 'enable_lidar', 'enable_livox', 'enable_realsense',
             'livox_xyz', 'livox_rpy', 'realsense_xyz', 'realsense_rpy')
    mappings = {name: LaunchConfiguration(name).perform(context) for name in names}
    if not Path(mappings['controllers_file']).is_file():
        raise RuntimeError(f"Controller configuration not found: {mappings['controllers_file']}")
    description = xacro.process_file(str(share / 'urdf/jetauto.xacro'), mappings=mappings)
    return [Node(
        package='robot_state_publisher', executable='robot_state_publisher',
        name='robot_state_publisher', namespace='jetauto', output='screen',
        parameters=[{'robot_description': description.toxml(), 'use_sim_time': True,
                     'frame_prefix': 'jetauto/'}],
    )]


def generate_launch_description():
    """Declare model switches and publish the description."""
    share = Path(get_package_share_directory('jetauto_simulation'))
    defaults = {
        'controllers_file': str(share / 'params/controllers.yaml'),
        'enable_lidar': 'true', 'enable_livox': 'true', 'enable_realsense': 'true',
        'livox_xyz': '0.025 0 0.28', 'livox_rpy': '0 0 0',
        'realsense_xyz': '0.15 0 0.20', 'realsense_rpy': '0 0 0',
    }
    return LaunchDescription([
        *[DeclareLaunchArgument(key, default_value=value) for key, value in defaults.items()],
        OpaqueFunction(function=publish_description),
    ])
