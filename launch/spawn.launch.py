"""Spawn JetAuto in an existing Gazebo Classic server and activate its controllers."""
from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, EmitEvent, IncludeLaunchDescription
from launch.actions import RegisterEventHandler
from launch.event_handlers import OnProcessExit
from launch.events import Shutdown
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def after_success(action, label):
    """Advance only after the previous process completed successfully."""
    def on_exit(event, context):
        if event.returncode != 0:
            return [EmitEvent(event=Shutdown(reason=f'{label} failed: {event.returncode}'))]
        return [] if action is None else [action]
    return on_exit


def generate_launch_description():
    """Wait for spawning before loading the broadcaster and differential controller."""
    share = Path(get_package_share_directory('jetauto_simulation'))
    description = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(str(share / 'launch/robot_description.launch.py')))
    spawn = Node(
        package='gazebo_ros', executable='spawn_entity.py', output='screen',
        arguments=['-entity', 'jetauto', '-topic', '/jetauto/robot_description',
                   '-timeout', '120', '-x', LaunchConfiguration('x'),
                   '-y', LaunchConfiguration('y'), '-z', LaunchConfiguration('z'),
                   '-Y', LaunchConfiguration('yaw')],
    )
    broadcaster = Node(
        package='controller_manager', executable='spawner', output='screen',
        arguments=['joint_state_broadcaster', '--controller-manager',
                   '/jetauto/controller_manager', '--controller-manager-timeout', '120'],
    )
    drive = Node(
        package='controller_manager', executable='spawner', output='screen',
        arguments=['diff_drive_controller', '--controller-manager',
                   '/jetauto/controller_manager', '--controller-manager-timeout', '120'],
    )
    return LaunchDescription([
        *[DeclareLaunchArgument(key, default_value=value) for key, value in
          {'x': '0.0', 'y': '0.0', 'z': '0.1', 'yaw': '0.0'}.items()],
        description,
        RegisterEventHandler(OnProcessExit(
            target_action=spawn, on_exit=after_success(broadcaster, 'Robot spawn'))),
        RegisterEventHandler(OnProcessExit(
            target_action=broadcaster, on_exit=after_success(drive, 'Joint state broadcaster'))),
        RegisterEventHandler(OnProcessExit(
            target_action=drive, on_exit=after_success(None, 'Differential drive controller'))),
        spawn,
    ])
