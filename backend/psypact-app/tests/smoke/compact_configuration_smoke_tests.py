#!/usr/bin/env python3
"""PsyPact entry point for the shared compact-configuration smoke test.

The default run only checks the public active-member list. The shared write tests
replace the compact and jurisdiction configuration records, so this entry does not
call them. See tests/smoke/README.md.
"""

from _common_smoke import add_common_python_to_path

add_common_python_to_path()

from common_smoke_test.compact_configuration_smoke_tests import (  # noqa: E402
    test_active_member_jurisdictions,
)
from smoke_common import load_smoke_test_env  # noqa: E402

if __name__ == '__main__':
    load_smoke_test_env()
    test_active_member_jurisdictions()
