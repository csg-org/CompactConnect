#!/usr/bin/env python3
"""
Smoke tests for external CDR credential validation of uploaded licenses.

Each case uploads a license through the State API for a test practitioner, waits for the CDR validation listener to
check it, and verifies the validation result stored on the license record. Cases that fail validation also send the
state's operations team an email, which goes to the address you pass in so you can check each one by eye.

Cases:
  not_uploaded          No rdCredId uploaded                      -> INVALID / ID_NOT_UPLOADED
  not_found             An id CDR has no record of                -> INVALID / ID_NOT_FOUND
  invalid               An id CDR reports as not valid            -> INVALID / ID_INVALID
  valid_mismatch        A valid id, last name differs             -> INVALID / DETAILS_MISMATCH (familyName)
  invalid_mismatch      An invalid id, birthday differs           -> INVALID / ID_INVALID_AND_DETAILS_MISMATCH
                                                                     (dateOfBirth)
  valid_mismatch_all    A valid id, first name, last name and     -> INVALID / DETAILS_MISMATCH
                        birthday all differ                          (givenName, familyName, dateOfBirth)
  invalid_mismatch_two  An invalid id, first name and birthday    -> INVALID / ID_INVALID_AND_DETAILS_MISMATCH
                        differ                                       (givenName, dateOfBirth)
  valid                 A valid id whose details match (control)  -> VALID, and no email is sent

Requirements:
  - the environment has `cdr_validation_endpoint` configured, the `compact-connect/env/<env>/cdr/token` secret
    exists
  - the Secrets Manager secret `compact-connect/smoke-tests/<ENVIRONMENT_NAME>/cdr-test-practitioners` exists (see
    config.py and README.md for its shape). It holds real practitioners' ids, names and birthdays, so it is kept in
    AWS and never in a file. The ids must really return the matching results from the CDR service.

For the duration of the run the test jurisdiction's operations team emails are set to the address you pass in; the
original list is put back at the end, even if a case fails.

Run from backend/dietitian-app:
  python tests/smoke/cdr_validation_smoke_tests.py --email me@example.com
  python tests/smoke/cdr_validation_smoke_tests.py --email me@example.com --cases not_found invalid
"""

import argparse
import time
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta

from smoke_common import (
    SmokeTestFailureException,
    cleanup_test_provider_records,
    config,
    create_test_app_client,
    create_test_staff_user,
    delete_test_app_client,
    delete_test_staff_user,
    get_license_type_abbreviation,
    get_staff_user_auth_headers,
    load_smoke_test_env,
    logger,
    query_provider_by_name,
    upload_license_record,
)

TEST_COMPACT = 'diet'
TEST_JURISDICTION = 'oh'
TEST_LICENSE_TYPE = 'dietitian'
TEST_APP_CLIENT_NAME = 'test-cdr-validation-smoke-client'
# The validation listener waits up to 60 seconds to fill a batch, on top of ingest's own batching
VALIDATION_MAX_WAIT_SECONDS = 660
# The listener stores a result, and only then looks up the state's recipients and sends the email. The test sees the
# stored result, so it waits this long before putting the original recipients back, or the email could go to them
NOTIFICATION_GRACE_SECONDS = 30
VALIDATION_CHECK_INTERVAL_SECONDS = 15
OPERATIONS_EMAILS_FIELD = 'jurisdictionOperationsTeamEmails'


@dataclass
class CdrCase:
    name: str
    description: str
    expected_status: str
    expected_reason: str
    expected_mismatched_fields: list[str]
    # the email subject to look for in the inbox, or None if no email is expected
    expected_email_subject: str | None
    ssn: str
    # builds the license fields to upload: rdCredId and the personal details
    build_upload: callable = field(repr=False, default=None)


def _next_day(iso_date: str) -> str:
    return (date.fromisoformat(iso_date) + timedelta(days=1)).isoformat()


def _matching(credential: dict) -> dict:
    return dict(credential)


def _not_uploaded() -> dict:
    # a made up person, with no credential id
    return {'givenName': 'CdrSmokeNotUploaded', 'familyName': 'CdrSmokeTest', 'dateOfBirth': '1980-01-31'}


def _not_found() -> dict:
    return {
        'rdCredId': config.cdr_id_not_found,
        'givenName': 'CdrSmokeNotFound',
        'familyName': 'CdrSmokeTest',
        'dateOfBirth': '1980-01-31',
    }


def _valid_mismatch() -> dict:
    credential = _matching(config.cdr_valid_credential)
    credential['familyName'] = f'{credential["familyName"]}Smoketest'
    return credential


def _invalid_mismatch() -> dict:
    credential = _matching(config.cdr_invalid_credential)
    credential['dateOfBirth'] = _next_day(credential['dateOfBirth'])
    return credential


def _valid_mismatch_all() -> dict:
    credential = _matching(config.cdr_valid_credential)
    credential['givenName'] = f'{credential["givenName"]}Smoketest'
    credential['familyName'] = f'{credential["familyName"]}Smoketest'
    credential['dateOfBirth'] = _next_day(credential['dateOfBirth'])
    return credential


def _invalid_mismatch_two() -> dict:
    credential = _matching(config.cdr_invalid_credential)
    credential['givenName'] = f'{credential["givenName"]}Smoketest'
    credential['dateOfBirth'] = _next_day(credential['dateOfBirth'])
    return credential


CASES = [
    CdrCase(
        'not_uploaded',
        'license uploaded without an rdCredId',
        'INVALID',
        'ID_NOT_UPLOADED',
        [],
        'Licenses uploaded without a credential ID (1 license)',
        '999-99-9101',
        _not_uploaded,
    ),
    CdrCase(
        'not_found',
        'rdCredId that CDR has no record of',
        'INVALID',
        'ID_NOT_FOUND',
        [],
        'Credential IDs not found (1 license)',
        '999-99-9102',
        _not_found,
    ),
    CdrCase(
        'invalid',
        'rdCredId CDR reports as not valid, details match',
        'INVALID',
        'ID_INVALID',
        [],
        'Credential IDs are not valid (1 license)',
        '999-99-9103',
        lambda: _matching(config.cdr_invalid_credential),
    ),
    CdrCase(
        'valid_mismatch',
        'valid rdCredId, last name differs from CDR',
        'INVALID',
        'DETAILS_MISMATCH',
        ['familyName'],
        'Credential details do not match licenses (1 license)',
        '999-99-9104',
        _valid_mismatch,
    ),
    CdrCase(
        'invalid_mismatch',
        'invalid rdCredId, date of birth differs from CDR',
        'INVALID',
        'ID_INVALID_AND_DETAILS_MISMATCH',
        ['dateOfBirth'],
        'Credential IDs are not valid and details do not match licenses (1 license)',
        '999-99-9105',
        _invalid_mismatch,
    ),
    CdrCase(
        'valid_mismatch_all',
        'valid rdCredId, first name, last name and date of birth all differ from CDR',
        'INVALID',
        'DETAILS_MISMATCH',
        ['givenName', 'familyName', 'dateOfBirth'],
        'Credential details do not match licenses (1 license)',
        '999-99-9107',
        _valid_mismatch_all,
    ),
    CdrCase(
        'invalid_mismatch_two',
        'invalid rdCredId, first name and date of birth differ from CDR',
        'INVALID',
        'ID_INVALID_AND_DETAILS_MISMATCH',
        ['givenName', 'dateOfBirth'],
        'Credential IDs are not valid and details do not match licenses (1 license)',
        '999-99-9108',
        _invalid_mismatch_two,
    ),
    CdrCase(
        'valid',
        'valid rdCredId, details match (control: no email)',
        'VALID',
        None,
        [],
        None,
        '999-99-9106',
        lambda: _matching(config.cdr_valid_credential),
    ),
]


def _jurisdiction_config_key() -> dict:
    return {'pk': f'{TEST_COMPACT}#CONFIGURATION', 'sk': f'{TEST_COMPACT}#JURISDICTION#{TEST_JURISDICTION}'}


def _set_operations_emails(emails: list[str]):
    config.compact_configuration_dynamodb_table.update_item(
        Key=_jurisdiction_config_key(),
        UpdateExpression='SET #emails = :emails',
        ConditionExpression='attribute_exists(pk)',
        ExpressionAttributeNames={'#emails': OPERATIONS_EMAILS_FIELD},
        ExpressionAttributeValues={':emails': emails},
    )


def _get_operations_emails() -> list[str]:
    item = config.compact_configuration_dynamodb_table.get_item(Key=_jurisdiction_config_key()).get('Item')
    if item is None:
        raise SmokeTestFailureException(
            f'No jurisdiction configuration for {TEST_JURISDICTION} in {TEST_COMPACT}. Configure the state first '
            f'(see compact_configuration_smoke_tests.py), as the emails are sent to its operations team.'
        )
    return list(item.get(OPERATIONS_EMAILS_FIELD, []))


def _get_license_record(provider_id: str) -> dict | None:
    abbreviation = get_license_type_abbreviation(TEST_LICENSE_TYPE)
    return config.provider_user_dynamodb_table.get_item(
        Key={
            'pk': f'{TEST_COMPACT}#PROVIDER#{provider_id}',
            'sk': f'{TEST_COMPACT}#PROVIDER#license/{TEST_JURISDICTION}/{abbreviation}#',
        }
    ).get('Item')


def _license_number(case: CdrCase) -> str:
    return f'CDR-SMOKE-{case.name}'


def _find_case_provider(case: CdrCase, upload: dict, *, staff_headers: dict, staff_email: str, wait: bool = True):
    """
    Find the practitioner this case uploaded. Providers are found by name, which the smoke test cannot make unique
    (the names are those CDR holds), so a provider is only accepted if its license is the one this case uploaded.
    Anything else is somebody else's data, and is never read as a result or deleted. Names are never logged.
    """
    start = time.time()
    while True:
        provider_id = query_provider_by_name(
            staff_headers, TEST_COMPACT, upload['givenName'], upload['familyName'], staff_user_email=staff_email
        )
        if provider_id:
            record = _get_license_record(provider_id)
            if record and record.get('licenseNumber') == _license_number(case):
                return provider_id
        if not wait or time.time() - start >= VALIDATION_MAX_WAIT_SECONDS:
            return None
        logger.info(f"[{case.name}] waiting for this case's provider to be created...")
        time.sleep(VALIDATION_CHECK_INTERVAL_SECONDS)


def _wait_for_validation(provider_id: str, since: datetime) -> dict:
    """Poll the license record until the listener has stored a result on it that is from this run."""
    start = time.time()
    while time.time() - start < VALIDATION_MAX_WAIT_SECONDS:
        record = _get_license_record(provider_id)
        # A result left by an earlier, interrupted run must not count, so it has to be newer than this case's upload
        if record and record.get('cdrValidationStatus') and _is_after(record.get('cdrValidationDate'), since):
            logger.info(f'Validation result stored after {time.time() - start:.0f} seconds')
            return record
        time.sleep(VALIDATION_CHECK_INTERVAL_SECONDS)
    raise SmokeTestFailureException(
        f'No validation result was stored within {VALIDATION_MAX_WAIT_SECONDS} seconds. Check that the '
        f'CDR endpoint and token are configured, and the '
        f'CdrValidationListener queue and dead letter queue.'
    )


def _is_after(stored: str | None, since: datetime) -> bool:
    # a minute of slack for clock differences between this machine and AWS
    return bool(stored) and datetime.fromisoformat(stored) >= since - timedelta(seconds=60)


def _check_result(case: CdrCase, record: dict):
    actual = {
        'status': record.get('cdrValidationStatus'),
        'reason': record.get('cdrValidationReason'),
        'mismatchedFields': sorted(record.get('cdrValidationMismatchedFields', [])),
    }
    expected = {
        'status': case.expected_status,
        'reason': case.expected_reason,
        'mismatchedFields': sorted(case.expected_mismatched_fields),
    }
    if actual != expected:
        raise SmokeTestFailureException(f'[{case.name}] expected {expected} but the license record has {actual}')
    if not record.get('cdrValidationDate'):
        raise SmokeTestFailureException(f'[{case.name}] the license record has no cdrValidationDate')


def run_case(case: CdrCase, *, client_id: str, client_secret: str, staff_headers: dict, staff_email: str):
    logger.info(f'--- {case.name}: {case.description}')
    upload = case.build_upload()
    started = datetime.now(UTC)
    provider_id = None
    upload_accepted = False
    try:
        upload_license_record(
            client_id=client_id,
            client_secret=client_secret,
            compact=TEST_COMPACT,
            jurisdiction=TEST_JURISDICTION,
            data_overrides={
                'licenseType': TEST_LICENSE_TYPE,
                'licenseNumber': _license_number(case),
                'ssn': case.ssn,
                'licenseStatus': 'active',
                'compactEligibility': 'eligible',
                **upload,
            },
        )
        upload_accepted = True
        provider_id = _find_case_provider(case, upload, staff_headers=staff_headers, staff_email=staff_email)
        if provider_id is None:
            raise SmokeTestFailureException(f'[{case.name}] the uploaded license never appeared as its own provider')
        _check_result(case, _wait_for_validation(provider_id, started))
        logger.info(f'✅ [{case.name}] stored {case.expected_status} {case.expected_reason or ""}'.rstrip())
    finally:
        if upload_accepted:
            _clean_up_case(case, upload, provider_id, staff_headers=staff_headers, staff_email=staff_email)


def _clean_up_case(case: CdrCase, upload: dict, provider_id: str | None, *, staff_headers: dict, staff_email: str):
    """Remove what this case created, even when it failed part way (e.g. before its provider was found)."""
    try:
        if provider_id is None:
            provider_id = _find_case_provider(
                case, upload, staff_headers=staff_headers, staff_email=staff_email, wait=False
            )
        if provider_id:
            cleanup_test_provider_records(provider_id, TEST_COMPACT)
        else:
            logger.warning(
                f'[{case.name}] could not find the provider to clean up. Records for license number '
                f'{_license_number(case)} in {TEST_COMPACT}/{TEST_JURISDICTION} may be left in the provider table '
                f'and must be removed by hand.'
            )
    except Exception as e:  # noqa: BLE001 cleanup must report, not hide the case's own result
        logger.warning(
            f'[{case.name}] cleanup failed ({e}). Records for license number {_license_number(case)} '
            f'may be left in the provider table and must be removed by hand.'
        )


def run_cdr_validation_smoke_tests(email: str, case_names: list[str] | None = None):
    cases = [case for case in CASES if not case_names or case.name in case_names]
    if not cases:
        raise SmokeTestFailureException(f'No cases selected. Choose from: {[case.name for case in CASES]}')

    # Fail before changing anything if a selected case lacks its configuration
    for case in cases:
        case.build_upload()

    client_id = staff_email = staff_user_sub = None
    original_emails = _get_operations_emails()
    passed, failed = [], {}
    cleanup_errors = []
    cases_started = False
    try:
        _set_operations_emails([email])
        logger.info(f'{TEST_JURISDICTION} operations team emails set to {email} for this run')

        client_credentials = create_test_app_client(TEST_APP_CLIENT_NAME, TEST_COMPACT, TEST_JURISDICTION)
        client_id = client_credentials['client_id']
        staff_email = f'test-cdr-validation-{TEST_JURISDICTION}@ccSmokeTestFakeEmail.com'
        staff_user_sub = create_test_staff_user(
            email=staff_email,
            compact=TEST_COMPACT,
            jurisdiction=TEST_JURISDICTION,
            permissions={'actions': {'admin'}, 'jurisdictions': {TEST_JURISDICTION: {'write', 'admin'}}},
        )
        staff_headers = get_staff_user_auth_headers(staff_email)

        for case in cases:
            cases_started = True
            try:
                run_case(
                    case,
                    client_id=client_id,
                    client_secret=client_credentials['client_secret'],
                    staff_headers=staff_headers,
                    staff_email=staff_email,
                )
                passed.append(case)
            except Exception as e:  # noqa: BLE001 keep going so one bad case doesn't hide the rest
                logger.error(f'❌ [{case.name}] {e}')
                failed[case.name] = str(e)
    finally:
        if cases_started:
            # Also when a case failed or timed out: its license may still be on its way to the state's email
            logger.info(f'Waiting {NOTIFICATION_GRACE_SECONDS} seconds for the notification emails to be sent...')
            time.sleep(NOTIFICATION_GRACE_SECONDS)
        # Each step is attempted whether or not the one before it worked, so a failure to restore the emails cannot
        # leave the app client and staff user behind. Failures are reported at the end.
        for description, step in (
            ('restore the original operations team emails', lambda: _set_operations_emails(original_emails)),
            ('delete the app client', lambda: client_id and delete_test_app_client(client_id)),
            (
                'delete the staff user',
                lambda: (
                    staff_email and staff_user_sub and delete_test_staff_user(staff_email, staff_user_sub, TEST_COMPACT)
                ),
            ),
        ):
            try:
                step()
            except Exception as e:  # noqa: BLE001
                logger.error(f'Failed to {description}: {e}')
                cleanup_errors.append(description)
        if cleanup_errors:
            logger.error(f'CLEANUP INCOMPLETE. Do these by hand: {cleanup_errors}')
        else:
            logger.info('Restored the original operations team emails and removed the test client and user')

    logger.info(f'{len(passed)} of {len(cases)} cases stored the expected result')
    expected_emails = [case for case in passed if case.expected_email_subject]
    if expected_emails:
        logger.info(f'Now check the inbox for {email}. Expect one email per line, from the state operations team:')
        for case in expected_emails:
            logger.info(f'  [{case.name}] "{case.expected_email_subject}"')
        if any(case.expected_email_subject is None for case in passed):
            logger.info('  and none for the "valid" case')
        for case in expected_emails:
            if case.expected_mismatched_fields:
                logger.info(f'  [{case.name}] should name the mismatched field: {case.expected_mismatched_fields}')
    problems = []
    if failed:
        problems.append(f'Failed cases: {failed}')
    if cleanup_errors:
        problems.append(f'Cleanup incomplete, do these by hand: {cleanup_errors}')
    if problems:
        raise SmokeTestFailureException('. '.join(problems))


if __name__ == '__main__':
    load_smoke_test_env()
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument(
        '--email',
        default=None,
        help='address that receives the notification emails (default: CC_TEST_SMOKE_TEST_NOTIFICATION_EMAIL)',
    )
    parser.add_argument(
        '--cases', nargs='*', choices=[case.name for case in CASES], help='run only these cases (default: all)'
    )
    args = parser.parse_args()
    run_cdr_validation_smoke_tests(args.email or config.smoke_test_notification_email, args.cases)
