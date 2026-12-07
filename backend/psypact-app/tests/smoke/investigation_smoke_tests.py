#!/usr/bin/env python3
"""PsyPact entry point for the shared investigation smoke test.

The shared main() hardcodes compact cosm. This script sets the compact constant
the copied helpers read, then runs a PsyPact staff user across every jurisdiction.
"""

from _common_smoke import add_common_python_to_path

add_common_python_to_path()

from common_smoke_test import investigation_smoke_tests as shared  # noqa: E402
from common_smoke_test.cosmetology_smoke_common import (  # noqa: E402
    get_all_provider_database_records as _provider_records,
)
from provider_fixture import disposable_provider  # noqa: E402
from smoke_common import JURISDICTIONS  # noqa: E402


def _psypact_provider_records(compact: str = 'psypact', provider_id: str | None = None):
    """The shared helpers default the partition to cosm. These cases use the PsyPact provider."""
    return _provider_records(compact=compact, provider_id=provider_id)


shared.get_all_provider_database_records = _psypact_provider_records

_requests_patch = shared.requests.patch


def _patch_with_psypact_encumbrance_category(url, *args, **kwargs):
    """The shared close body uses a Cosmetology category. PsyPact accepts its own list."""
    body = kwargs.get('json')
    encumbrance = body.get('encumbrance') if isinstance(body, dict) else None
    categories = encumbrance.get('clinicalPrivilegeActionCategories') if isinstance(encumbrance, dict) else None
    if categories == ['consumer harm']:
        encumbrance['clinicalPrivilegeActionCategories'] = ['Other']
    return _requests_patch(url, *args, **kwargs)


shared.requests.patch = _patch_with_psypact_encumbrance_category


def main():
    """Run all investigation smoke tests for PsyPact."""
    shared.INVESTIGATION_SMOKE_COMPACT = 'psypact'
    shared.logger.info('Starting investigation smoke tests...')

    shared.load_smoke_test_env()
    with disposable_provider('investigation'):
        _run_investigation_cases()


def _run_investigation_cases():
    staff_user_email = None
    staff_user_sub = None
    try:
        shared.setup_test_environment()

        staff_user_email = 'test-investigation-admin@example.com'
        staff_user_sub = shared.create_test_staff_user(
            email=staff_user_email,
            compact='psypact',
            jurisdiction='co',
            permissions={
                'actions': {'admin'},
                'jurisdictions': {jurisdiction: {'admin'} for jurisdiction in JURISDICTIONS},
            },
        )

        auth_headers = shared.get_staff_user_auth_headers(staff_user_email)

        shared.setup_test_environment()
        shared.test_create_privilege_investigation(auth_headers)
        shared.test_close_privilege_investigation(auth_headers)

        shared.setup_test_environment()
        shared.test_create_privilege_investigation(auth_headers)
        shared.test_close_privilege_investigation_with_encumbrance(auth_headers)

        shared.setup_test_environment()
        shared.test_create_license_investigation(auth_headers)
        shared.test_close_license_investigation(auth_headers)

    except Exception as e:  # noqa: BLE001
        shared.logger.error(f'Investigation smoke tests failed: {str(e)}')
        raise
    finally:
        if staff_user_email and staff_user_sub:
            shared.delete_test_staff_user(staff_user_email, staff_user_sub, 'psypact')
        shared.clean_investigation_records()

    shared.logger.info('All investigation smoke tests passed!')


if __name__ == '__main__':
    main()
