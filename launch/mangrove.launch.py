"""Start the private mangrove world using its own launch, then spawn JetAuto."""
from pathlib import Path

from ament_index_python.packages import get_package_share_directory, PackageNotFoundError
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription, OpaqueFunction
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration


def launch_mangrove(context):
    """Require the private workspace overlay; never substitute a different world."""
    package = LaunchConfiguration('world_package').perform(context)
    try:
        share = Path(get_package_share_directory(package))
    except PackageNotFoundError as error:
        raise RuntimeError(
            f'{package} is not installed. Source the private world workspace, or start '
            'mangrove separately and run jetauto_simulation spawn.launch.py.') from error
    launch_file = share / 'launch' / LaunchConfiguration('world_launch').perform(context)
    if not launch_file.is_file():
        raise RuntimeError(f'World launch file not found: {launch_file}')
    return [IncludeLaunchDescription(
        PythonLaunchDescriptionSource(str(launch_file)),
        launch_arguments={'world': LaunchConfiguration('world'),
                          'gui': LaunchConfiguration('gui'),
                          'load_usv': LaunchConfiguration('load_usv')}.items(),
    )]


def generate_launch_description():
    """Start laser_rahcm_simulation with an explicit USV-loading option."""
    share = Path(get_package_share_directory('jetauto_simulation'))
    return LaunchDescription([
        DeclareLaunchArgument('world_package', default_value='laser_rahcm_simulation'),
        DeclareLaunchArgument('world_launch', default_value='world.launch.py'),
        DeclareLaunchArgument('world', default_value='mangrove.world'),
        DeclareLaunchArgument('gui', default_value='true'),
        DeclareLaunchArgument(
            'load_usv', default_value='false', choices=['true', 'false'],
            description='Load the world USV as well as JetAuto when true.'),
        OpaqueFunction(function=launch_mangrove),
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(str(share / 'launch/spawn.launch.py'))),
    ])
