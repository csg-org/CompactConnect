import json
import logging
import os
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from glob import glob
from random import randint
from unittest.mock import patch

import boto3
from faker import Faker
from moto import mock_aws

from tests import TstLambdas

logger = logging.getLogger(__name__)
logging.basicConfig()
logger.setLevel(logging.DEBUG if os.environ.get('DEBUG', 'false') == 'true' else logging.INFO)


@mock_aws
class TstFunction(TstLambdas):
    """Base class to set up Moto mocking and create mock AWS resources for functional testing"""

    def assertDictPartialMatch(self, expected: dict, actual: dict):  # noqa: N802 emulating TestCase style here
        for key, value in expected.items():
            try:
                self.assertEqual(value, actual[key], f'Expected {key}: {value} but got {key}: {actual[key]}')
            except KeyError:
                self.fail(f'Missing expected key, {key}')

    def setUp(self):  # noqa: N801 invalid-name
        super().setUp()

        # we want to see any diffs in failed tests, regardless of how large the object is
        self.maxDiff = None

        self.build_resources()

        # these must be imported within the tests, since they import modules which require
        # environment variables that are not set until the TstLambdas class is initialized
        import cc_common.config
        import common_lambdas.config as shared_config

        cc_common.config.config = cc_common.config._Config()  # noqa: SLF001 protected-access
        shared_config.config = cc_common.config.config
        self.config = cc_common.config.config
        import common_test.test_constants as test_constants
        import common_test.test_data_generator as test_data_generator

        # These tests build provider records through the shared generator. Point that
        # generator at the psypact psychologist so the stored compact matches the requests.
        test_constants.DEFAULT_COMPACT = 'psypact'
        test_constants.DEFAULT_LICENSE_TYPE = 'psychologist'
        test_constants.DEFAULT_LICENSE_TYPE_ABBREVIATION = 'psych'
        test_data_generator.DEFAULT_COMPACT = 'psypact'
        test_data_generator.DEFAULT_LICENSE_TYPE = 'psychologist'
        test_data_generator.DEFAULT_LICENSE_TYPE_ABBREVIATION = 'psych'

        self.test_data_generator = test_data_generator.TestDataGenerator

        self.addCleanup(self.delete_resources)

    def build_resources(self):
        self.create_provider_table()
        self.create_staff_users_table()
        self.create_ssn_table()
        self.create_rate_limiting_table()
        self.create_compact_configuration_table()
        self.create_staff_user_pool()

        boto3.client('events').create_event_bus(Name=os.environ['EVENT_BUS_NAME'])

        # Create a new Cognito user pool for providers
        cognito_client = boto3.client('cognito-idp')
        user_pool_name = 'TestProviderUserPool'
        user_pool_response = cognito_client.create_user_pool(
            PoolName=user_pool_name,
            AliasAttributes=['email'],
            UsernameAttributes=['email'],
        )
        os.environ['PROVIDER_USER_POOL_ID'] = user_pool_response['UserPool']['Id']
        self._provider_user_pool_id = user_pool_response['UserPool']['Id']

        # create the UI client for testing authentication
        ui_client_response = cognito_client.create_user_pool_client(
            UserPoolId=self._provider_user_pool_id,
            ClientName='TestUiClient',
            RefreshTokenValidity=3600,
            TokenValidityUnits={'RefreshToken': 'seconds'},
            ExplicitAuthFlows=[
                'ALLOW_USER_SRP_AUTH',
                'ALLOW_ADMIN_USER_PASSWORD_AUTH',
                'ALLOW_REFRESH_TOKEN_AUTH',
            ],
        )
        os.environ['PROVIDER_USER_POOL_CLIENT_ID'] = ui_client_response['UserPoolClient']['ClientId']
        self._provider_user_pool_client_id = ui_client_response['UserPoolClient']['ClientId']

    def create_staff_user_pool(self):
        # Create a new Cognito user pool
        cognito_client = boto3.client('cognito-idp')
        user_pool_name = 'TestUserPool'
        user_pool_response = cognito_client.create_user_pool(
            PoolName=user_pool_name,
            AliasAttributes=['email'],
            UsernameAttributes=['email'],
        )
        os.environ['USER_POOL_ID'] = user_pool_response['UserPool']['Id']
        self._user_pool_id = user_pool_response['UserPool']['Id']

    def create_staff_users_table(self):
        self._staff_users_table = boto3.resource('dynamodb').create_table(
            AttributeDefinitions=[
                {'AttributeName': 'pk', 'AttributeType': 'S'},
                {'AttributeName': 'sk', 'AttributeType': 'S'},
                {'AttributeName': 'famGiv', 'AttributeType': 'S'},
            ],
            TableName=self.config.users_table_name,
            KeySchema=[{'AttributeName': 'pk', 'KeyType': 'HASH'}, {'AttributeName': 'sk', 'KeyType': 'RANGE'}],
            BillingMode='PAY_PER_REQUEST',
            GlobalSecondaryIndexes=[
                {
                    'IndexName': os.environ['FAM_GIV_INDEX_NAME'],
                    'KeySchema': [
                        {'AttributeName': 'sk', 'KeyType': 'HASH'},
                        {'AttributeName': 'famGiv', 'KeyType': 'RANGE'},
                    ],
                    'Projection': {'ProjectionType': 'ALL'},
                },
            ],
        )

    def create_provider_table(self):
        self._provider_table = boto3.resource('dynamodb').create_table(
            AttributeDefinitions=[
                {'AttributeName': 'pk', 'AttributeType': 'S'},
                {'AttributeName': 'sk', 'AttributeType': 'S'},
                {'AttributeName': 'providerFamGivMid', 'AttributeType': 'S'},
                {'AttributeName': 'providerDateOfUpdate', 'AttributeType': 'S'},
                {'AttributeName': 'licenseGSIPK', 'AttributeType': 'S'},
                {'AttributeName': 'licenseGSISK', 'AttributeType': 'S'},
                {'AttributeName': 'licenseNumber', 'AttributeType': 'S'},
                {'AttributeName': 'licenseUploadDateGSIPK', 'AttributeType': 'S'},
                {'AttributeName': 'licenseUploadDateGSISK', 'AttributeType': 'S'},
            ],
            TableName=os.environ['PROVIDER_TABLE_NAME'],
            KeySchema=[{'AttributeName': 'pk', 'KeyType': 'HASH'}, {'AttributeName': 'sk', 'KeyType': 'RANGE'}],
            BillingMode='PAY_PER_REQUEST',
            GlobalSecondaryIndexes=[
                {
                    'IndexName': os.environ['PROV_FAM_GIV_MID_INDEX_NAME'],
                    'KeySchema': [
                        {'AttributeName': 'sk', 'KeyType': 'HASH'},
                        {'AttributeName': 'providerFamGivMid', 'KeyType': 'RANGE'},
                    ],
                    'Projection': {'ProjectionType': 'ALL'},
                },
                {
                    'IndexName': os.environ['PROV_DATE_OF_UPDATE_INDEX_NAME'],
                    'KeySchema': [
                        {'AttributeName': 'sk', 'KeyType': 'HASH'},
                        {'AttributeName': 'providerDateOfUpdate', 'KeyType': 'RANGE'},
                    ],
                    'Projection': {'ProjectionType': 'ALL'},
                },
                {
                    'IndexName': os.environ['LICENSE_GSI_NAME'],
                    'KeySchema': [
                        {'AttributeName': 'licenseGSIPK', 'KeyType': 'HASH'},
                        {'AttributeName': 'licenseGSISK', 'KeyType': 'RANGE'},
                    ],
                    'Projection': {'ProjectionType': 'ALL'},
                },
                {
                    'IndexName': os.environ['LICENSE_NUMBER_GSI_NAME'],
                    'KeySchema': [
                        {'AttributeName': 'licenseGSIPK', 'KeyType': 'HASH'},
                        {'AttributeName': 'licenseNumber', 'KeyType': 'RANGE'},
                    ],
                    'Projection': {
                        'ProjectionType': 'INCLUDE',
                        'NonKeyAttributes': ['providerId', 'ssnLastFour'],
                    },
                },
                {
                    'IndexName': 'licenseUploadDateGSI',
                    'KeySchema': [
                        {'AttributeName': 'licenseUploadDateGSIPK', 'KeyType': 'HASH'},
                        {'AttributeName': 'licenseUploadDateGSISK', 'KeyType': 'RANGE'},
                    ],
                    'Projection': {
                        'ProjectionType': 'INCLUDE',
                        'NonKeyAttributes': ['providerId'],
                    },
                },
            ],
        )

    def create_ssn_table(self):
        self._ssn_table = boto3.resource('dynamodb').create_table(
            AttributeDefinitions=[
                {'AttributeName': 'pk', 'AttributeType': 'S'},
                {'AttributeName': 'sk', 'AttributeType': 'S'},
                {'AttributeName': 'providerIdGSIpk', 'AttributeType': 'S'},
            ],
            TableName=os.environ['SSN_TABLE_NAME'],
            KeySchema=[
                {'AttributeName': 'pk', 'KeyType': 'HASH'},
                {'AttributeName': 'sk', 'KeyType': 'RANGE'},
            ],
            BillingMode='PAY_PER_REQUEST',
            GlobalSecondaryIndexes=[
                {
                    'IndexName': os.environ['SSN_INDEX_NAME'],
                    'KeySchema': [
                        {'AttributeName': 'providerIdGSIpk', 'KeyType': 'HASH'},
                        {'AttributeName': 'sk', 'KeyType': 'RANGE'},
                    ],
                    'Projection': {'ProjectionType': 'ALL'},
                },
            ],
        )

    def create_rate_limiting_table(self):
        self._rate_limiting_table = boto3.resource('dynamodb').create_table(
            AttributeDefinitions=[
                {'AttributeName': 'pk', 'AttributeType': 'S'},
                {'AttributeName': 'sk', 'AttributeType': 'S'},
            ],
            TableName=os.environ['RATE_LIMITING_TABLE_NAME'],
            KeySchema=[{'AttributeName': 'pk', 'KeyType': 'HASH'}, {'AttributeName': 'sk', 'KeyType': 'RANGE'}],
            BillingMode='PAY_PER_REQUEST',
        )

    def create_compact_configuration_table(self):
        """Create the compact configuration table for testing."""
        self._compact_configuration_table = boto3.resource('dynamodb').create_table(
            AttributeDefinitions=[
                {'AttributeName': 'pk', 'AttributeType': 'S'},
                {'AttributeName': 'sk', 'AttributeType': 'S'},
            ],
            TableName=os.environ['COMPACT_CONFIGURATION_TABLE_NAME'],
            KeySchema=[
                {'AttributeName': 'pk', 'KeyType': 'HASH'},
                {'AttributeName': 'sk', 'KeyType': 'RANGE'},
            ],
            BillingMode='PAY_PER_REQUEST',
        )

    def delete_resources(self):
        self._provider_table.delete()
        self._staff_users_table.delete()
        self._ssn_table.delete()
        self._compact_configuration_table.delete()
        self._rate_limiting_table.delete()
        boto3.client('events').delete_event_bus(Name=os.environ['EVENT_BUS_NAME'])

        # Delete the Cognito user pool
        cognito_client = boto3.client('cognito-idp')
        cognito_client.delete_user_pool_client(
            UserPoolId=self._provider_user_pool_id,
            ClientId=self._provider_user_pool_client_id,
        )
        cognito_client.delete_user_pool(UserPoolId=self._provider_user_pool_id)

    def _load_compact_configuration(self, overrides: dict):
        with open('../common/tests/resources/dynamo/compact.json') as f:
            compact_data = json.load(f, parse_float=Decimal)
            compact_data.update(overrides)
            self._compact_configuration_table.put_item(Item=compact_data)

    def _load_jurisdiction_configuration(self, overrides: dict):
        with open('../common/tests/resources/dynamo/jurisdiction.json') as f:
            jurisdiction_data = json.load(f, parse_float=Decimal)
            jurisdiction_data.update(overrides)
            self._compact_configuration_table.put_item(Item=jurisdiction_data)

    @staticmethod
    def _as_psypact_record(record):
        """Canned fixtures still describe aslp. Store them as the psypact psychologist."""

        def project(value):
            if isinstance(value, str):
                return (
                    value.replace('aslp', 'psypact')
                    .replace('/slp#', '/psych#')
                    .replace('speech-language pathologist', 'psychologist')
                )
            if isinstance(value, list):
                return [project(item) for item in value]
            if isinstance(value, dict):
                return {key: project(item) for key, item in value.items()}
            if isinstance(value, set):
                return {project(item) for item in value}
            return value

        return project(record)

    def _expected_provider_response(self, filename: str) -> dict:
        """Load a canned provider response and align it with the psypact record the API returns."""
        with open(filename) as f:
            expected = json.load(f)
        expected = self._as_psypact_record(expected)
        expected.pop('jurisdictionUploadedLicenseStatus', None)
        expected.pop('jurisdictionUploadedCompactEligibility', None)
        for license_record in expected.get('licenses', []):
            license_record.pop('npi', None)
        for privilege in expected.get('privileges', []):
            for field in (
                'activeSince',
                'attestations',
                'compactTransactionId',
                'dateOfIssuance',
                'dateOfRenewal',
                'dateOfUpdate',
                'privilegeId',
            ):
                privilege.pop(field, None)
        return expected

    def _load_provider_data(self):
        """Use the canned test resources to load a basic provider to the DB"""
        test_resources = glob('../common/tests/resources/dynamo/*.json')

        def privilege_jurisdictions_to_set(obj: dict):
            if obj.get('type') == 'provider' and 'privilegeJurisdictions' in obj:
                obj['privilegeJurisdictions'] = set(obj['privilegeJurisdictions'])
            return obj

        for resource in test_resources:
            with open(resource) as f:
                if resource.endswith('user.json'):
                    # skip the staff user test data, as it is not stored in the provider table
                    continue
                record = json.load(f, object_hook=privilege_jurisdictions_to_set, parse_float=Decimal)
                record = self._as_psypact_record(record)

            logger.debug('Loading resource, %s: %s', resource, str(record))
            if record['type'] == 'provider-ssn':
                self._ssn_table.put_item(Item=record)
            else:
                self._provider_table.put_item(Item=record)

    def _generate_providers(
        self,
        *,
        home: str,
        privilege_jurisdiction: str | None,
        start_serial: int,
        names: tuple[tuple[str, str]] = (),
        date_of_update: datetime | None = None,
    ):
        """Generate 10 providers with one license and one privilege
        :param home: The jurisdiction for the license
        :param privilege_jurisdiction: The jurisdiction for the privilege
        :param start_serial: Starting number for last portion of the provider's SSN
        :param names: A list of tuples, each containing a family name and given name
        :param date_of_update: Fixed date to use for provider updates, if None uses random dates
        """
        from copy import deepcopy

        from boto3.dynamodb.types import TypeSerializer
        from cc_common.data_model.data_client import DataClient
        from cc_common.data_model.provider_record_util import ProviderRecordUtility
        from cc_common.data_model.schema import LicenseRecordSchema
        from cc_common.data_model.schema.license import LicenseData
        from cc_common.data_model.schema.license.ingest import LicenseIngestSchema

        with open('../common/tests/resources/ingest/preprocessor-sqs-message.json') as f:
            license_template = json.load(f)

        name_faker = Faker(['en_US', 'ja_JP', 'es_MX'])
        data_client = DataClient(self.config)
        license_schema = LicenseIngestSchema()
        license_record_schema = LicenseRecordSchema()
        serializer = TypeSerializer()

        # Generate 10 providers, each with a license and a privilege
        for name_idx, ssn_serial in enumerate(range(start_serial, start_serial - 10, -1)):
            license_post = json.loads(json.dumps(license_template))

            # Use a requested name, if provided
            try:
                family_name, given_name = names[name_idx]
            except IndexError:
                family_name = name_faker.unique.last_name()
                given_name = name_faker.unique.first_name()

            ssn = f'{randint(100, 999)}-{randint(10, 99)}-{ssn_serial}'
            license_post.update(
                {
                    'compact': 'psypact',
                    'jurisdiction': home,
                    'licenseNumber': f'TEST-{ssn_serial}',
                    'licenseType': 'psychologist',
                    'licenseStatus': 'active',
                    'compactEligibility': 'eligible',
                    'dateOfIssuance': '2020-01-01',
                    'dateOfExpiration': '2050-01-01',
                    'familyName': family_name,
                    'givenName': given_name,
                    'middleName': name_faker.unique.first_name(),
                    'ssn': ssn,
                    'dateOfBirth': '1980-01-01',
                    'homeAddressStreet1': '123 Test St',
                    'homeAddressCity': 'Test City',
                    'homeAddressState': 'TS',
                    'homeAddressPostalCode': '12345',
                }
            )

            # Use provided date_of_update or generate random variation in dateOfUpdate values to sort by
            patch_kwargs = {}
            if date_of_update is not None:
                # Use the provided fixed date
                patch_kwargs['new_callable'] = lambda: date_of_update
            else:
                # Use random dates for variation
                patch_kwargs['new_callable'] = lambda: (
                    datetime.now(tz=UTC).replace(microsecond=0) - timedelta(days=randint(1, 365))
                )

            provider_id = data_client.get_or_create_provider_id(compact='psypact', ssn=ssn)
            license_post.pop('ssn')
            license_post.pop('eventTime', None)
            license_post['providerId'] = provider_id
            license_post['ssnLastFour'] = ssn[-4:]

            with patch(
                'cc_common.config._Config.current_standard_datetime',
                **patch_kwargs,
            ):
                posted_license_record = license_record_schema.load(
                    json.loads(license_record_schema.dumps(license_schema.load(license_post)))
                )
                posted_license_record['firstUploadDate'] = self.config.current_standard_datetime
                license_data = LicenseData.create_new(deepcopy(posted_license_record))
                provider_record = ProviderRecordUtility.populate_provider_record(
                    current_provider_record=None,
                    license_record=posted_license_record,
                    privilege_records=[],
                )
                self.config.dynamodb_client.transact_write_items(
                    TransactItems=[
                        {
                            'Put': {
                                'TableName': self.config.provider_table_name,
                                'Item': serializer.serialize(license_data.serialize_to_database_record())['M'],
                            }
                        },
                        {
                            'Put': {
                                'TableName': self.config.provider_table_name,
                                'Item': serializer.serialize(provider_record.serialize_to_database_record())['M'],
                            }
                        },
                    ]
                )

            # Add a privilege
            provider_user_records = data_client.get_provider_user_records(
                compact='psypact',
                provider_id=provider_id,
            )
            if privilege_jurisdiction:
                data_client.create_provider_privileges(
                    compact='psypact',
                    provider_id=provider_id,
                    provider_record=provider_user_records.get_provider_record(),
                    jurisdiction_postal_abbreviations=[privilege_jurisdiction],
                    license_expiration_date=date(2050, 6, 6),
                    compact_transaction_id='1234567890',
                    existing_privileges_for_license=[],
                    license_type='psychologist',
                    # This attestation id/version pair is defined in the 'privilege.json' file under the
                    # common/tests/resources/dynamo directory
                    attestations=[{'attestationId': 'jurisprudence-confirmation', 'version': '1'}],
                )

    def _create_provider_cognito_user(self, *, email: str, provider_id: str, compact: str, password: str):
        """
        Create a Cognito user in the provider user pool.

        :param email: The email address for the user
        :param provider_id: the id of the provider
        :param compact: the compact the provider is in
        :param password: the compact the provider is in
        :return: The Cognito sub (user ID)
        """
        from cc_common.utils import get_sub_from_user_attributes

        user_attributes = [
            {'Name': 'email', 'Value': email},
            {'Name': 'email_verified', 'Value': 'true'},
            {'Name': 'custom:compact', 'Value': compact.lower()},
            {'Name': 'custom:providerId', 'Value': str(provider_id)},
        ]

        user_data = self.config.cognito_client.admin_create_user(
            UserPoolId=self.config.provider_user_pool_id,
            Username=email,
            UserAttributes=user_attributes,
        )

        self.config.cognito_client.admin_set_user_password(
            UserPoolId=self.config.provider_user_pool_id, Username=email, Password=password, Permanent=True
        )
        return get_sub_from_user_attributes(user_data['User']['Attributes'])
