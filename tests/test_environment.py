import platform
import shutil
import subprocess

import brian2
import numpy
import pytest
import sklearn


def test_python_version():
    assert tuple(map(int, platform.python_version_tuple()[:2])) >= (3, 11)


def test_cpu_libraries_import():
    assert numpy.__version__
    assert sklearn.__version__
    assert brian2.__version__
    assert pytest.__version__


def test_blender_headless():
    blender = shutil.which("blender")
    assert blender, "Blender must be installed and on PATH"
    result = subprocess.run(
        [blender, "-b", "--factory-startup", "--python-expr", "import bpy; print('BLENDER_OK', bpy.app.version_string)"],
        check=True, capture_output=True, text=True, timeout=60,
    )
    assert "BLENDER_OK" in result.stdout
