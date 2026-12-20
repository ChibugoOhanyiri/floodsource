"""FS-001 smoke tests: the package and the main libraries import.

If one of these fails, the conda environment is broken or incomplete.
"""

import importlib

import pytest

LIBRARIES = [
    "numpy",
    "pandas",
    "scipy",
    "rasterio",
    "geopandas",
    "shapely",
    "pyproj",
    "pydantic",
    "yaml",
    "ee",
    "pystac",
    "matplotlib",
    "whitebox",
]


def test_package_imports():
    import floodsource

    assert floodsource.__version__ == "0.1.0"


@pytest.mark.parametrize("name", LIBRARIES)
def test_library_imports(name):
    importlib.import_module(name)


def test_python_version():
    import sys

    assert sys.version_info[:2] == (3, 11)
