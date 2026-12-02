"""Verify the private world argument contract without requiring its repository."""
import importlib.util
from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchContext
import pytest


@pytest.mark.parametrize('load_usv', ['true', 'false'])
def test_forwards_world_gui_and_load_usv(tmp_path, monkeypatch, load_usv):
    """Both USV settings must reach the private world unchanged."""
    path = Path(get_package_share_directory('jetauto_simulation'))
    spec = importlib.util.spec_from_file_location(
        'jetauto_mangrove_launch', path / 'launch/mangrove.launch.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    (tmp_path / 'launch').mkdir()
    (tmp_path / 'launch/world.launch.py').write_text('# Stub for launch argument inspection.\n')
    packages = []

    def package_share(name):
        packages.append(name)
        return str(tmp_path)

    monkeypatch.setattr(module, 'get_package_share_directory', package_share)
    context = LaunchContext()
    context.launch_configurations.update({
        'world_package': 'laser_rahcm_simulation', 'world_launch': 'world.launch.py',
        'world': 'mangrove.world', 'gui': 'true', 'load_usv': load_usv,
    })
    actions = module.launch_mangrove(context)
    assert packages == ['laser_rahcm_simulation']
    arguments = dict(actions[0].launch_arguments)
    assert {key: value.perform(context) for key, value in arguments.items()} == {
        'world': 'mangrove.world', 'gui': 'true', 'load_usv': load_usv,
    }
