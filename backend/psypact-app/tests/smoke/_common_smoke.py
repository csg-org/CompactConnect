from pathlib import Path

import common_smoke_test

# Installed package root that contains common_smoke_test/.
COMMON_PYTHON = Path(common_smoke_test.__file__).resolve().parent.parent


def add_common_python_to_path() -> None:
    """common_smoke_test is imported from the installed common-lambdas package."""
    return
