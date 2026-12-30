from __future__ import annotations

import shutil
from pathlib import Path

_STAGE_IGNORE = shutil.ignore_patterns('tests', '__pycache__', '*.pyc', '.ruff_cache', '.pytest_cache', 'entries')
_WHEEL_NAME = 'common_lambdas-0.1.0-py3-none-any.whl'


def _wheel_source() -> Path:
    return Path(__file__).resolve().parents[2] / 'common-python' / 'dist' / _WHEEL_NAME


def installed_lambdas_dir() -> Path:
    """Return the lambdas package-data directory from the installed common-lambdas wheel."""
    from common_lambdas_paths import lambdas_dir

    return lambdas_dir()


def copy_local_common_lambdas_wheel(entry: str | Path) -> Path | None:
    """Copy the local wheel into a layer entry so bundling can pip-install it with --find-links.

    Layer bundling cannot see a path outside the layer entry. When the package is public,
    this copy is unnecessary and the pin in requirements.txt is enough.
    """
    entry_path = Path(entry)
    if not entry_path.is_dir():
        return None
    if 'fixtures' in entry_path.resolve().parts:
        return None
    requirements = entry_path / 'requirements.txt'
    if not requirements.is_file() or 'common-lambdas' not in requirements.read_text(encoding='utf-8'):
        return None

    source = _wheel_source()
    if not source.is_file():
        existing = entry_path / _WHEEL_NAME
        return existing if existing.is_file() else None

    dest = entry_path / _WHEEL_NAME
    shutil.copy2(source, dest)
    return dest


def stage_shared_lambda_overlay(lambda_dir: str) -> str:
    """Build a gitignored Lambda zip root from the installed library, then the app directory.

    Installed lambdas/<lambda_dir> is copied first. The app's lambdas/python/<lambda_dir>
    is copied over it, so an app file replaces the shared file at the same path. Tests are
    left out of the zip. The result is lambdas/python/.shared-stage/<lambda_dir>, which is gitignored.
    """
    shared_dir = installed_lambdas_dir() / lambda_dir
    app_dir = Path('lambdas', 'python', lambda_dir)
    dest = Path('lambdas', 'python', '.shared-stage', lambda_dir)
    if dest.exists():
        shutil.rmtree(dest)
    if shared_dir.is_dir():
        shutil.copytree(shared_dir, dest, ignore=_STAGE_IGNORE)
    else:
        dest.mkdir(parents=True)
    if app_dir.is_dir():
        shutil.copytree(app_dir, dest, ignore=_STAGE_IGNORE, dirs_exist_ok=True)
    return str(dest)
