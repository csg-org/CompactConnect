import json
import logging
import os
from functools import cached_property

import boto3
from aws_lambda_powertools import Logger

logging.basicConfig()
logger = Logger()
logger.setLevel(logging.DEBUG if os.environ.get('DEBUG', 'false').lower() == 'true' else logging.INFO)


class _Config:
    @property
    def api_base_url(self):
        return os.environ['CC_TEST_API_BASE_URL']

    @property
    def state_api_base_url(self):
        return os.environ['CC_TEST_STATE_API_BASE_URL']

    @property
    def state_auth_url(self):
        return os.environ['CC_TEST_STATE_AUTH_URL']

    @property
    def cognito_state_auth_user_pool_id(self):
        return os.environ['CC_TEST_COGNITO_STATE_AUTH_USER_POOL_ID']

    @property
    def environment_name(self):
        return os.environ['ENVIRONMENT_NAME']

    @property
    def aws_region(self):
        return os.environ['AWS_DEFAULT_REGION']

    @property
    def license_upload_rollback_step_function_arn(self):
        return os.environ['CC_TEST_ROLLBACK_STEP_FUNCTION_ARN']

    @property
    def provider_user_dynamodb_table(self):
        return boto3.resource('dynamodb').Table(os.environ['CC_TEST_PROVIDER_DYNAMO_TABLE_NAME'])

    @property
    def data_events_dynamodb_table(self):
        return boto3.resource('dynamodb').Table(os.environ['CC_TEST_DATA_EVENT_DYNAMO_TABLE_NAME'])

    @property
    def transaction_history_dynamodb_table(self):
        return boto3.resource('dynamodb').Table(os.environ['CC_TEST_TRANSACTION_HISTORY_DYNAMO_TABLE_NAME'])

    @property
    def staff_users_dynamodb_table(self):
        return boto3.resource('dynamodb').Table(os.environ['CC_TEST_STAFF_USER_DYNAMO_TABLE_NAME'])

    @property
    def compact_configuration_dynamodb_table(self):
        return boto3.resource('dynamodb').Table(os.environ['CC_TEST_COMPACT_CONFIGURATION_DYNAMO_TABLE_NAME'])

    @property
    def compact_configuration_table_name(self):
        return os.environ['CC_TEST_COMPACT_CONFIGURATION_DYNAMO_TABLE_NAME']

    @property
    def cognito_staff_user_client_id(self):
        return os.environ['CC_TEST_COGNITO_STAFF_USER_POOL_CLIENT_ID']

    @property
    def cognito_staff_user_pool_id(self):
        return os.environ['CC_TEST_COGNITO_STAFF_USER_POOL_ID']

    @property
    def cognito_provider_user_client_id(self):
        return os.environ['CC_TEST_COGNITO_PROVIDER_USER_POOL_CLIENT_ID']

    @property
    def cognito_provider_user_pool_id(self):
        return os.environ['CC_TEST_COGNITO_PROVIDER_USER_POOL_ID']

    @property
    def test_provider_user_username(self):
        return os.environ['CC_TEST_PROVIDER_USER_USERNAME']

    @property
    def test_provider_user_password(self):
        return os.environ['CC_TEST_PROVIDER_USER_PASSWORD']

    @property
    def test_provider_mock_ssn(self):
        """The mock SSN the test provider user's license records are currently stored under."""
        return os.environ['CC_TEST_PROVIDER_MOCK_SSN']

    @property
    def test_provider_original_provider_id(self):
        """The provider id the test provider's records live under when their SSN is CC_TEST_PROVIDER_MOCK_SSN.

        Used by the full migration smoke test to detect and recover from a prior run that was interrupted
        after migrating the test provider off of this provider id but before migrating it back.
        """
        return os.environ['CC_TEST_PROVIDER_ORIGINAL_PROVIDER_ID']

    @property
    def provider_user_bucket_name(self):
        """The provider users' S3 bucket, which holds practitioner-uploaded documents."""
        return os.environ['CC_TEST_PROVIDER_USER_BUCKET_NAME']

    @property
    def sandbox_authorize_net_api_login_id(self):
        return os.environ['SANDBOX_AUTHORIZE_NET_API_LOGIN_ID']

    @property
    def sandbox_authorize_net_transaction_key(self):
        return os.environ['SANDBOX_AUTHORIZE_NET_TRANSACTION_KEY']

    @property
    def smoke_test_notification_email(self):
        return os.environ['CC_TEST_SMOKE_TEST_NOTIFICATION_EMAIL']

    @property
    def cdr_test_practitioners_secret_name(self) -> str:
        """
        The Secrets Manager secret holding the real CDR practitioners the CDR validation smoke tests use.

        They are real people, so their names and birthdays are kept in the AWS account rather than in
        smoke_tests_env.json. The secret is JSON of this shape:
            {
              "notFoundId": "an id CDR has no record of",
              "invalid": {"rdCredId": "...", "givenName": "...", "familyName": "...", "dateOfBirth": "YYYY-MM-DD"},
              "valid": {"rdCredId": "...", "givenName": "...", "familyName": "...", "dateOfBirth": "YYYY-MM-DD"}
            }
        "invalid" is an id CDR reports as not valid, "valid" one it reports as valid. The name and birthday are what
        CDR holds for that id.
        """
        return os.environ.get(
            'CC_TEST_CDR_PRACTITIONERS_SECRET_NAME',
            f'compact-connect/smoke-tests/{self.environment_name}/cdr-test-practitioners',
        )

    @cached_property
    def _cdr_test_practitioners(self) -> dict:
        # Read once per run; never written to disk or logged
        client = boto3.client('secretsmanager')
        try:
            secret = client.get_secret_value(SecretId=self.cdr_test_practitioners_secret_name)
        except client.exceptions.ResourceNotFoundException as e:
            raise RuntimeError(
                f'Secret {self.cdr_test_practitioners_secret_name} not found. See the CDR section of '
                f'tests/smoke/README.md for how to create it.'
            ) from e
        return json.loads(secret['SecretString'])

    @property
    def cdr_id_not_found(self) -> str:
        """A credential id the CDR service has no record of"""
        return self._cdr_test_practitioners['notFoundId']

    @property
    def cdr_invalid_credential(self) -> dict:
        """A credential id CDR knows (CredStatus N), with the name and birthday CDR holds for it"""
        return dict(self._cdr_test_practitioners['invalid'])

    @property
    def cdr_valid_credential(self) -> dict:
        """A credential id CDR knows (CredStatus Y), with the name and birthday CDR holds for it"""
        return dict(self._cdr_test_practitioners['valid'])

    @cached_property
    def cognito_client(self):
        return boto3.client('cognito-idp')


def load_smoke_test_env():
    with open(os.path.join(os.path.dirname(__file__), 'smoke_tests_env.json')) as env_file:
        env_vars = json.load(env_file)
        os.environ.update(env_vars)


load_smoke_test_env()
config = _Config()
