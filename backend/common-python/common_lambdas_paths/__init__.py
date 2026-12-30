"""Return installed paths for shared lambda files and test fixtures."""

from pathlib import Path

_PACKAGE_ROOT = Path(__file__).resolve().parent


def lambdas_dir() -> Path:
    """Return the installed ``lambdas/`` package-data directory."""
    return _PACKAGE_ROOT / 'lambdas'


def fixtures_dir() -> Path:
    """Return the shared fixture tree used by copied lambda tests."""
    return lambdas_dir() / 'common' / 'tests' / 'resources'
