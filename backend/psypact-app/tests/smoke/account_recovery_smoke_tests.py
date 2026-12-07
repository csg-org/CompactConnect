#!/usr/bin/env python3
"""PsyPact entry point for the shared account-recovery smoke test."""

from _common_smoke import add_common_python_to_path

add_common_python_to_path()

from common_smoke_test.account_recovery_smoke_tests import (  # noqa: E402
    test_account_recovery_flow,
    test_account_recovery_wrong_password,
)
from provider_fixture import disposable_provider  # noqa: E402
from smoke_common import load_smoke_test_env  # noqa: E402


def run(*, include_inbox_flow: bool) -> None:
    """Run the automated recovery checks. The inbox flow still waits for a recovery email."""
    load_smoke_test_env()
    with disposable_provider('account-recovery'):
        test_account_recovery_wrong_password()
        if include_inbox_flow:
            test_account_recovery_flow()


if __name__ == '__main__':
    run(include_inbox_flow=True)
