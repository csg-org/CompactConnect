"""Create one PSYPACT provider for a smoke run and delete that user when the run ends.

The records come from the PSYPRO migration schemas, the same path the application
workflow smoke test uses. Shared smoke helpers read the provider id and login from
the environment, so this sets those values for the duration of the run.
"""

import importlib.util
import os
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

from boto3.dynamodb.conditions import Key
from smoke_common import SmokeTestFailureException, cleanup_test_provider_records, config, logger

PROVIDER_PASSWORD = 'TestPass123!'  # noqa: S105 test credential for the provider created by this run
COMPACT = 'psypact'
_TOKEN_ENV = 'TEST_PROVIDER_USER_ID_TOKEN'  # noqa: S105 env var name, not a credential
_PROVIDER_ENV_KEYS = (
    'CC_TEST_PROVIDER_USER_USERNAME',
    'CC_TEST_PROVIDER_USER_PASSWORD',
    'CC_TEST_PROVIDER_ID',
    _TOKEN_ENV,
)


def _load_migrate():
    """The migration module is the only place that dumps provider-table items."""
    module_path = Path(__file__).resolve().parents[2] / 'lambdas' / 'python' / 'psypro-source-query' / 'migrate.py'
    spec = importlib.util.spec_from_file_location('psypro_source_migrate', module_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def migrated_provider_items(email: str) -> list[dict]:
    """One approved practitioner, dumped by the same schemas the migration writes."""
    migrate = _load_migrate()
    expiration = (datetime.now(UTC).date() + timedelta(days=365)).isoformat()
    result = migrate.plan_migration(
        approval_rows=[
            {
                'UserId': 1,
                'authorizationType': 'APIT',
                'ApprovalDate': '2026-01-01',
                'dateOfExpiration': expiration,
                'renewalStatus': 0,
            }
        ],
        home_rows=[{'UserId': 1, 'Abbreviation': 'CO'}],
        demographics={
            1: {
                'firstName': 'Smoke',
                'lastName': 'Provider',
                'birthDate': '1980-01-02',
                'ssn': '1234',
                'mailingAddress1': '1 Main St',
                'mailingCity': 'Denver',
                'mailingState': 'CO',
                'mailingZip': '80202',
            }
        },
        emails={1: email},
        licenses=[
            {
                'userId': 1,
                'jurisdiction': 'CO',
                'licenseType': 'Psychologist',
                'licensureNumber': 'SMOKE-1',
                'issueDate': '2019-05-01',
                'status': 'Active',
            }
        ],
        home_declarations=[
            {
                'userId': 1,
                'StateAbbreviation': 'CO',
                'validated': True,
                'UpdatedAt': '2026-01-01T00:00:00+00:00',
            }
        ],
    )
    missing = {'provider', 'license', 'authorization'} - {item['type'] for item in result['items']}
    if missing:
        raise SmokeTestFailureException(
            'Migration schemas did not produce '
            + ', '.join(sorted(missing))
            + f' records (skippedProviders={result["skippedProviders"]}, skippedLicenses={result["skippedLicenses"]})'
        )
    provider_id = migrate.provider_id_for_email(email)
    if any(item.get('providerId') != provider_id for item in result['items']):
        raise SmokeTestFailureException(f'Migration did not use the email-derived provider id for {email}')
    for item in result['items']:
        if item.get('type') == 'provider':
            item['compactConnectRegisteredEmailAddress'] = email
    return result['items']


def _provider_id(items: list[dict]) -> str:
    provider = next(item for item in items if item.get('type') == 'provider')
    return provider['providerId']


def _require_empty_provider_partition(provider_id: str, compact: str) -> None:
    partition_key = f'{compact}#PROVIDER#{provider_id}'
    existing = config.provider_user_dynamodb_table.query(KeyConditionExpression=Key('pk').eq(partition_key), Limit=1)
    if existing.get('Items'):
        raise SmokeTestFailureException(
            f'Provider {provider_id} already has records. Refusing to replace them for this run.'
        )


def _create_provider_user(email: str, provider_id: str, compact: str) -> None:
    """Create the Cognito user whose token carries the email-derived provider id."""
    config.cognito_client.admin_create_user(
        UserPoolId=config.cognito_provider_user_pool_id,
        Username=email,
        UserAttributes=[
            {'Name': 'email', 'Value': email},
            {'Name': 'email_verified', 'Value': 'true'},
            {'Name': 'custom:compact', 'Value': compact},
            {'Name': 'custom:providerId', 'Value': provider_id},
        ],
        MessageAction='SUPPRESS',
    )
    config.cognito_client.admin_set_user_password(
        UserPoolId=config.cognito_provider_user_pool_id,
        Username=email,
        Password=PROVIDER_PASSWORD,
        Permanent=True,
    )
    logger.info('Created provider user %s', email)


def _delete_provider_user(email: str) -> None:
    config.cognito_client.admin_delete_user(UserPoolId=config.cognito_provider_user_pool_id, Username=email)
    logger.info('Deleted provider user %s', email)


def _put_provider_records(items: list[dict]) -> None:
    with config.provider_user_dynamodb_table.batch_writer() as batch:
        for item in items:
            batch.put_item(Item=item)
    logger.info('Wrote %s migrated provider records', len(items))


@contextmanager
def disposable_provider(email_prefix: str) -> Iterator[dict]:
    """Create a provider, point the smoke env at that user, and delete the user on exit.

    Yields a dict with email, provider_id, and compact.
    """
    email = f'{email_prefix}-{uuid4().hex[:8]}@example.com'
    items = migrated_provider_items(email)
    provider_id = _provider_id(items)
    _require_empty_provider_partition(provider_id, COMPACT)
    created_user = False
    wrote_records = False
    previous = {key: os.environ.get(key) for key in _PROVIDER_ENV_KEYS}
    try:
        _create_provider_user(email, provider_id, COMPACT)
        created_user = True
        _put_provider_records(items)
        wrote_records = True
        os.environ['CC_TEST_PROVIDER_USER_USERNAME'] = email
        os.environ['CC_TEST_PROVIDER_USER_PASSWORD'] = PROVIDER_PASSWORD
        os.environ['CC_TEST_PROVIDER_ID'] = provider_id
        os.environ.pop(_TOKEN_ENV, None)
        yield {'email': email, 'provider_id': provider_id, 'compact': COMPACT}
    finally:
        if wrote_records:
            cleanup_test_provider_records(provider_id, COMPACT)
        if created_user:
            _delete_provider_user(email)
        for key, value in previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
