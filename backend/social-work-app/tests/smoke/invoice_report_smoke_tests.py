# ruff: noqa: T201  we use print statements for smoke testing
#!/usr/bin/env python3
"""Smoke test for the monthly invoice, against a sandbox environment.

Uploads a paired single-state and multi-state license through the state API, waits for ingest to record
one invoice charge, then runs the invoice reporter manually and checks the zip it stored. The manual run
emails CC_TEST_SMOKE_TEST_NOTIFICATION_EMAIL, not compact operations.

Run from backend/social-work-app:

    python tests/smoke/invoice_report_smoke_tests.py

In addition to the license upload smoke test settings, smoke_tests_env.json needs
CC_TEST_INVOICE_REPORTER_LAMBDA_NAME and CC_TEST_INVOICE_REPORTS_BUCKET_NAME.

Ingest batches for up to 5 minutes at each of two queues, so this can take over 10 minutes.
"""

import io
import json
import time
from zipfile import ZipFile

import boto3
import requests
from boto3.dynamodb.conditions import Key
from botocore.config import Config
from compact_configuration_smoke_tests import test_jurisdiction_configuration
from config import config, logger
from smoke_common import (
    SmokeTestFailureException,
    cleanup_test_provider_records,
    create_test_app_client,
    create_test_staff_user,
    delete_test_app_client,
    delete_test_staff_user,
    get_client_auth_headers,
    get_provider_user_dynamodb_table,
    get_staff_user_auth_headers,
    wait_for_provider_creation,
)

COMPACT = 'socw'
JURISDICTION = 'az'
TEST_STAFF_USER_EMAIL = 'testStaffUserSocwInvoice@smokeTestFakeEmail.com'
TEST_APP_CLIENT_NAME = 'test-invoice-smoke-client'
MOCK_SSN = '999-66-6666'
GIVEN_NAME = 'Invoice'
FAMILY_NAME = 'SmokeTest'
MULTI_STATE_LICENSE_NUMBER = 'AZ-INVOICE-MS'
INVOICE_MONTH_INDEX_NAME = 'invoiceMonthGSI'


def _upload_license_pair(client_id: str, client_secret: str):
    licenses = [
        {
            'licenseNumber': license_number,
            'licenseScope': scope,
            'licenseType': 'licensed clinical social worker',
            'givenName': GIVEN_NAME,
            'familyName': FAMILY_NAME,
            'ssn': MOCK_SSN,
            'dateOfBirth': '1990-01-01',
            'dateOfIssuance': '2020-01-01',
            'dateOfExpiration': '2050-01-01',
            'homeAddressStreet1': '123 Invoice Test Street',
            'homeAddressCity': 'Phoenix',
            'homeAddressState': JURISDICTION.upper(),
            'homeAddressPostalCode': '85001',
            'compactEligibility': 'eligible',
            'licenseStatus': 'active',
        }
        for scope, license_number in (('single-state', 'AZ-INVOICE-SS'), ('multi-state', MULTI_STATE_LICENSE_NUMBER))
    ]
    response = requests.post(
        url=f'{config.state_api_base_url}/v1/compacts/{COMPACT}/jurisdictions/{JURISDICTION}/licenses',
        headers=get_client_auth_headers(client_id, client_secret, COMPACT, JURISDICTION),
        json=licenses,
        timeout=60,
    )
    if response.status_code != 200:
        raise SmokeTestFailureException(f'License upload failed: {response.status_code} {response.text}')


def _charges(provider_id: str) -> list[dict]:
    return get_provider_user_dynamodb_table().query(
        KeyConditionExpression=Key('pk').eq(f'{COMPACT}#PROVIDER#{provider_id}')
        & Key('sk').begins_with(f'{COMPACT}#PROVIDER#invoice/'),
        ConsistentRead=True,
    )['Items']


def test_license_pair_is_charged_once(provider_id: str) -> dict:
    # Both licenses may not have been ingested by the time the provider first appears
    for _ in range(12):
        charges = _charges(provider_id)
        if charges:
            break
        logger.info('No invoice charge yet. Retrying...')
        time.sleep(60)

    if len(charges) != 1:
        raise SmokeTestFailureException(f'Expected exactly one invoice charge, found {len(charges)}')

    charge = charges[0]
    expected = {'jurisdiction': JURISDICTION, 'category': 'new', 'licenseNumber': MULTI_STATE_LICENSE_NUMBER}
    for field, value in expected.items():
        if charge.get(field) != value:
            raise SmokeTestFailureException(f'Expected charge {field}={value!r}, found {charge.get(field)!r}')
    return charge


def wait_for_charge_on_billing_month_index(charge: dict):
    """The reporter reads the billing month index, which is updated shortly after the table."""
    for _ in range(30):
        items = get_provider_user_dynamodb_table().query(
            IndexName=INVOICE_MONTH_INDEX_NAME,
            KeyConditionExpression=Key('invoiceMonthGSIPK').eq(charge['invoiceMonthGSIPK'])
            & Key('invoiceMonthGSISK').eq(charge['invoiceMonthGSISK']),
        )['Items']
        if items:
            return
        time.sleep(2)
    raise SmokeTestFailureException('The invoice charge never appeared on the billing month index')


def test_manual_invoice_contains_the_charge(charge: dict):
    wait_for_charge_on_billing_month_index(charge)
    # The month ingest recorded, which may not be the current one by now
    billing_month = charge['invoiceMonthGSIPK'].rsplit('#', 1)[1]
    # Do not retry: a retry would send the invoice email again
    lambda_client = boto3.client('lambda', config=Config(read_timeout=16 * 60, retries={'total_max_attempts': 1}))
    response = lambda_client.invoke(
        FunctionName=config.invoice_reporter_lambda_name,
        InvocationType='RequestResponse',
        Payload=json.dumps(
            {
                'eventType': 'manual',
                'billingMonth': billing_month,
                'recipientEmail': config.smoke_test_notification_email,
            }
        ),
    )
    body = json.loads(response['Payload'].read())
    if response.get('FunctionError'):
        raise SmokeTestFailureException(f'Invoice reporter failed: {body}')

    [report_path] = body['reportS3Paths']
    zip_bytes = boto3.client('s3').get_object(Bucket=config.invoice_reports_bucket_name, Key=report_path)['Body'].read()
    with ZipFile(io.BytesIO(zip_bytes)) as archive:
        rows = [line for name in archive.namelist() for line in archive.read(name).decode().splitlines()]

    if sum(MULTI_STATE_LICENSE_NUMBER in row for row in rows) != 1:
        raise SmokeTestFailureException(f'Expected one invoice line for the test license in {report_path}')
    logger.info('Invoice zip contains the test charge', report_path=report_path)


if __name__ == '__main__':
    test_jurisdiction_configuration(JURISDICTION, recreate_compact_config=True)

    user_sub = None
    client_id = None
    provider_id = None
    try:
        user_sub = create_test_staff_user(
            email=TEST_STAFF_USER_EMAIL,
            compact=COMPACT,
            jurisdiction=JURISDICTION,
            permissions={'actions': {'admin'}, 'jurisdictions': {JURISDICTION: {'write', 'admin'}}},
        )
        client_credentials = create_test_app_client(TEST_APP_CLIENT_NAME, COMPACT, jurisdictions=[JURISDICTION])
        client_id = client_credentials['client_id']

        _upload_license_pair(client_id, client_credentials['client_secret'])
        provider_id = wait_for_provider_creation(
            staff_headers=get_staff_user_auth_headers(TEST_STAFF_USER_EMAIL),
            compact=COMPACT,
            given_name=GIVEN_NAME,
            family_name=FAMILY_NAME,
            max_wait_time=750,
            staff_user_email=TEST_STAFF_USER_EMAIL,
            poll_interval_seconds=60,
        )
        charge = test_license_pair_is_charged_once(provider_id)
        test_manual_invoice_contains_the_charge(charge)
        logger.info('Invoice smoke tests passed')
    finally:
        # Removes the charge along with the licenses. The SSN record cannot be deleted by developers.
        if provider_id:
            cleanup_test_provider_records(provider_id, COMPACT)
        if client_id:
            delete_test_app_client(client_id)
        if user_sub:
            delete_test_staff_user(TEST_STAFF_USER_EMAIL, user_sub=user_sub, compact=COMPACT)
