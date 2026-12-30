#!/usr/bin/env python3
"""Assemble the runtime common-python tree from origin directories."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

COMMON_PYTHON_ROOT = Path(__file__).resolve().parents[1]
ASSEMBLED_ROOT = COMMON_PYTHON_ROOT / '.assembled'
ORIGIN_DIRS = ('cosmetology-app', 'compact-connect')
RUNTIME_PREFIXES = ('common_lambdas', 'common_test', 'common_smoke_test', 'lambdas', 'tests')
_IGNORE = shutil.ignore_patterns('__pycache__', '*.pyc', '.ruff_cache', '.pytest_cache')
_UNCOPIED_FILES = (
    Path('common_lambdas/__init__.py'),
    Path('common_lambdas/data_model/jcc_record_type.py'),
    Path('common_lambdas/schema/__init__.py'),
    Path('common_lambdas/schema/license.py'),
    Path('common_smoke_test/__init__.py'),
)
_UNCOPIED_DIRS = (Path('common_lambdas_paths'),)


def assembled_root() -> Path:
    return ASSEMBLED_ROOT


def _copy_file(source: Path, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, dest)


def _copy_tree(source: Path, dest: Path) -> None:
    if not source.exists():
        return
    if source.is_file():
        _copy_file(source, dest)
        return
    shutil.copytree(source, dest, dirs_exist_ok=True, ignore=_IGNORE)


def _origin_runtime_files(origin_root: Path) -> dict[Path, Path]:
    files: dict[Path, Path] = {}
    if not origin_root.is_dir():
        return files
    for prefix in RUNTIME_PREFIXES:
        prefix_root = origin_root / prefix
        if not prefix_root.exists():
            continue
        for path in prefix_root.rglob('*'):
            if not path.is_file():
                continue
            if any(part in {'__pycache__', '.ruff_cache', '.pytest_cache'} for part in path.parts):
                continue
            files[path.relative_to(origin_root)] = path
    return files


def _origins_present() -> bool:
    return all((COMMON_PYTHON_ROOT / origin_name).is_dir() for origin_name in ORIGIN_DIRS)


def _assembled_packages_present() -> bool:
    return (ASSEMBLED_ROOT / 'common_lambdas').is_dir() and (ASSEMBLED_ROOT / 'common_lambdas_paths').is_dir()


def _copy_lambdas_into_paths_package() -> None:
    lambdas_root = ASSEMBLED_ROOT / 'lambdas'
    dest = ASSEMBLED_ROOT / 'common_lambdas_paths' / 'lambdas'
    if dest.exists():
        shutil.rmtree(dest)
    if lambdas_root.is_dir():
        shutil.copytree(lambdas_root, dest, ignore=_IGNORE)


def assemble_runtime(*, force: bool = True) -> Path:
    """Write the merged runtime tree to ``.assembled/`` and return that path."""
    if ASSEMBLED_ROOT.exists() and not force:
        return ASSEMBLED_ROOT

    if not _origins_present():
        if _assembled_packages_present():
            return ASSEMBLED_ROOT
        raise RuntimeError(
            'Cannot assemble the runtime tree: origin directories are missing and .assembled/ is incomplete.'
        )

    cosmo_files = _origin_runtime_files(COMMON_PYTHON_ROOT / 'cosmetology-app')
    jcc_files = _origin_runtime_files(COMMON_PYTHON_ROOT / 'compact-connect')
    collisions = sorted(set(cosmo_files) & set(jcc_files))
    if collisions:
        listed = '\n'.join(str(path) for path in collisions)
        raise RuntimeError(f'Origin directories write the same assembled path:\n{listed}')

    if ASSEMBLED_ROOT.exists():
        shutil.rmtree(ASSEMBLED_ROOT)
    ASSEMBLED_ROOT.mkdir(parents=True)

    for relative in _UNCOPIED_FILES:
        source = COMMON_PYTHON_ROOT / relative
        if source.is_file():
            _copy_file(source, ASSEMBLED_ROOT / relative)

    for relative in _UNCOPIED_DIRS:
        _copy_tree(COMMON_PYTHON_ROOT / relative, ASSEMBLED_ROOT / relative)

    for origin_name in ORIGIN_DIRS:
        origin_root = COMMON_PYTHON_ROOT / origin_name
        for prefix in RUNTIME_PREFIXES:
            _copy_tree(origin_root / prefix, ASSEMBLED_ROOT / prefix)

    _copy_lambdas_into_paths_package()
    return ASSEMBLED_ROOT


def main() -> int:
    assemble_runtime()
    print(f'Assembled runtime tree at {ASSEMBLED_ROOT}')  # noqa: T201
    return 0


if __name__ == '__main__':
    sys.exit(main())
