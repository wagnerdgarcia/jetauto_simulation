"""Check geometry, control wiring, sensor contracts, and optional configurations."""
from itertools import product
from pathlib import Path
import xml.etree.ElementTree as ET

from ament_index_python.packages import get_package_share_directory
import pytest
import xacro
import yaml


SHARE = Path(get_package_share_directory('jetauto_simulation'))


def model(**mappings):
    """Expand the actual installed model, including all of its Xacro fragments."""
    return ET.fromstring(xacro.process_file(
        str(SHARE / 'urdf/jetauto.xacro'), mappings=mappings).toxml())


def test_wheels_match_controller_geometry_and_interfaces():
    """Ensure both sides use real wheel feedback and equal forward axle signs."""
    robot = model()
    config = yaml.safe_load((SHARE / 'params/controllers.yaml').read_text())
    drive = config['/**/diff_drive_controller']['ros__parameters']
    control = robot.find('ros2_control')
    assert control.findtext('hardware/plugin') == 'gazebo_ros2_control/GazeboSystem'
    expected = drive['left_wheel_names'] + drive['right_wheel_names']
    assert {joint.attrib['name'] for joint in control.findall('joint')} == set(expected)
    poses = {}
    for name in expected:
        joint = robot.find(f"joint[@name='{name}']")
        assert joint.attrib['type'] == 'continuous'
        assert joint.find('axis').attrib['xyz'] == '0 1 0'
        poses[name] = [float(v) for v in joint.find('origin').attrib['xyz'].split()]
        link = robot.find(f"link[@name='{joint.find('child').attrib['link']}']")
        for geometry in ('visual', 'collision'):
            cylinder = link.find(f'{geometry}/geometry/cylinder')
            assert float(cylinder.attrib['radius']) == drive['wheel_radius']
            assert link.find(f'{geometry}/geometry/mesh') is None
        interfaces = control.find(f"joint[@name='{name}']")
        assert [item.attrib['name'] for item in interfaces.findall('command_interface')] == [
            'velocity']
        assert {item.attrib['name'] for item in interfaces.findall('state_interface')} == {
            'position', 'velocity'}
    left_y = poses[drive['left_wheel_names'][0]][1]
    right_y = poses[drive['right_wheel_names'][0]][1]
    assert left_y > 0 > right_y
    assert left_y - right_y == pytest.approx(drive['wheel_separation'])
    assert drive['open_loop'] is False
    assert drive['use_stamped_vel'] is False
    assert drive['tf_frame_prefix_enable'] is False
    assert drive['base_frame_id'] == 'jetauto/base_footprint'
    assert robot.find("link[@name='base_footprint']/inertial") is None


def test_no_competing_motion_or_odom_plugins():
    """ros2_control must be the only actuator plugin."""
    plugins = [p.attrib['filename'] for p in model().findall('.//plugin[@filename]')]
    assert plugins.count('libgazebo_ros2_control.so') == 1
    assert not any('planar_move' in p or 'diff_drive.so' in p or 'p3d' in p for p in plugins)


@pytest.mark.parametrize('lidar,livox,camera', product(('true', 'false'), repeat=3))
def test_sensor_switches(lidar, livox, camera):
    """Each flag removes only the requested sensor and its associated plugins."""
    robot = model(enable_lidar=lidar, enable_livox=livox, enable_realsense=camera)
    names = {sensor.attrib['name'] for sensor in robot.findall('.//sensor')}
    assert ('lidar' in names) == (lidar == 'true')
    assert ('jetauto/livox_lidar_sensor' in names) == (livox == 'true')
    assert ('jetauto/d435i_color' in names) == (camera == 'true')
    assert ('jetauto/d435i_imu' in names) == (camera == 'true')
    assert 'imu' in names


def test_camera_lookup_names_stereo_baseline_and_imu():
    """Match the names and extrinsics that the upstream camera plugin expects."""
    robot = model()
    plugin = robot.find(".//plugin[@filename='libRealsensePluginGazebo.so']")
    assert plugin.findtext('ros/namespace') == '/jetauto'
    assert plugin.findtext('parentFrameName') == 'jetauto/base_link'
    prefix = plugin.findtext('namespace') + '/' + plugin.findtext('camera_name') + '_'
    for suffix, kind in [('color', 'camera'), ('infra_stereo', 'multicamera'),
                         ('aligned_depth_to_color', 'depth')]:
        assert robot.find(f".//sensor[@name='{prefix}{suffix}']").attrib['type'] == kind
    stereo = robot.find(f".//sensor[@name='{prefix}infra_stereo']")
    ys = [float(c.findtext('pose').split()[1]) for c in stereo.findall('camera')]
    assert ys == pytest.approx([0.0175, -0.0325])
    assert ys[0] - ys[1] == pytest.approx(0.05)
    imu = robot.find(".//sensor[@name='jetauto/d435i_imu']/plugin")
    imu_frame = imu.findtext('robot_namespace') + '/' + imu.findtext('parent_frame_name')
    assert robot.find(f"link[@name='{imu_frame.removeprefix('jetauto/')}/imu']") is not None


def test_mount_overrides_match_livox_and_camera_tf():
    """Mount pose changes must reach both the physics model and plugin TF."""
    robot = model(livox_xyz='0.1 0.2 0.4', livox_rpy='0 0.3 0.4',
                  realsense_xyz='0.15 0.01 0.2', realsense_rpy='0.1 0 0.2')
    for name, filename, xyz_tags, rpy_tags in [
        ('livox', 'libLivoxPluginGazebo.so', ['sensor_x', 'sensor_y', 'sensor_z'],
         ['sensor_roll', 'sensor_pitch', 'sensor_yaw']),
        ('d435i', 'libRealsensePluginGazebo.so', ['x', 'y', 'z'], ['roll', 'pitch', 'yaw']),
    ]:
        joint = robot.find(f"joint[@name='{name}_mount_joint']/origin")
        plugin = robot.find(f".//plugin[@filename='{filename}']")
        for attr, tags in [('xyz', xyz_tags), ('rpy', rpy_tags)]:
            assert [float(v) for v in joint.attrib[attr].split()] == [
                float(plugin.findtext(tag)) for tag in tags]
    livox = robot.find(".//plugin[@filename='libLivoxPluginGazebo.so']")
    assert livox.findtext('csv_file_name') == 'mid360-real-centr.csv'
    assert livox.findtext('publish_pointcloud_type') == '2'
    sensor_pose = robot.find(".//sensor[@name='jetauto/livox_lidar_sensor']/pose")
    assert float(sensor_pose.text.split()[2]) == float(livox.findtext('lidar_z'))


def test_meshes_exist_in_installed_packages():
    """Catch incorrect package names and broken sensor/chassis resource URIs."""
    for mesh in model().findall('.//mesh'):
        uri = mesh.attrib['filename']
        assert uri.startswith('package://')
        package, relative = uri.removeprefix('package://').split('/', 1)
        assert (Path(get_package_share_directory(package)) / relative).is_file(), uri
