"""Start a Gazebo Classic world and spawn the JetAuto robot."""
from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription, OpaqueFunction
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration


def launch_world(context):
    """Validate the chosen world before starting Gazebo."""
    world = Path(LaunchConfiguration('world').perform(context)).expanduser().resolve()
    if not world.is_file():
        raise RuntimeError(f'World file not found: {world}')
    gazebo_share = Path(get_package_share_directory('gazebo_ros'))
    return [IncludeLaunchDescription(
        PythonLaunchDescriptionSource(str(gazebo_share / 'launch/gazebo.launch.py')),
        launch_arguments={'world': str(world), 'gui': LaunchConfiguration('gui'),
                          'verbose': 'true', 'pause': 'false'}.items(),
    )]


def generate_launch_description():
    """Use a small local world by default, or accept an absolute world path."""
    share = Path(get_package_share_directory('jetauto_simulation'))
    return LaunchDescription([
        DeclareLaunchArgument('world', default_value=str(share / 'worlds/empty.world')),
        DeclareLaunchArgument('gui', default_value='true'),
        OpaqueFunction(function=launch_world),
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(str(share / 'launch/spawn.launch.py'))),
    ])
