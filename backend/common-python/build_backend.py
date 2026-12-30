"""PEP 517 backend that assembles origin directories before packaging."""

from __future__ import annotations

import sys
from pathlib import Path

from setuptools import build_meta as _orig

_ROOT = Path(__file__).resolve().parent
_BIN = _ROOT / 'bin'
if str(_BIN) not in sys.path:
    sys.path.insert(0, str(_BIN))

from assemble_runtime import assemble_runtime  # noqa: E402


def _prepare() -> None:
    assemble_runtime()


def get_requires_for_build_wheel(config_settings=None):
    return _orig.get_requires_for_build_wheel(config_settings)


def get_requires_for_build_sdist(config_settings=None):
    return _orig.get_requires_for_build_sdist(config_settings)


def get_requires_for_build_editable(config_settings=None):
    return _orig.get_requires_for_build_editable(config_settings)


def prepare_metadata_for_build_wheel(metadata_directory, config_settings=None):
    _prepare()
    return _orig.prepare_metadata_for_build_wheel(metadata_directory, config_settings)


def prepare_metadata_for_build_editable(metadata_directory, config_settings=None):
    _prepare()
    return _orig.prepare_metadata_for_build_editable(metadata_directory, config_settings)


def build_wheel(wheel_directory, config_settings=None, metadata_directory=None):
    _prepare()
    return _orig.build_wheel(wheel_directory, config_settings, metadata_directory)


def build_sdist(sdist_directory, config_settings=None):
    _prepare()
    return _orig.build_sdist(sdist_directory, config_settings)


def build_editable(wheel_directory, config_settings=None, metadata_directory=None):
    _prepare()
    return _orig.build_editable(wheel_directory, config_settings, metadata_directory)


def __getattr__(name: str):
    return getattr(_orig, name)
