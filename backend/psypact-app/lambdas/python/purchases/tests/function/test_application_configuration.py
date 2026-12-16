import json
import os
from unittest import TestCase
from unittest.mock import MagicMock

os.environ.setdefault('AWS_DEFAULT_REGION', 'us-east-1')
os.environ.setdefault('AWS_REGION', 'us-east-1')
os.environ.setdefault('ALLOWED_ORIGINS', '["https://example.com"]')
os.environ.setdefault('COMPACTS', '["aslp", "octp", "coun", "psypact"]')
os.environ.setdefault('JURISDICTIONS', '["oh"]')
os.environ.setdefault(
    'LICENSE_TYPES',
    '{"psypact": [{"name": "psychologist", "abbreviation": "psy"}]}',
)

import boto3
from aws_lambda_powertools.utilities.typing import LambdaContext
from cc_common.psypact_config import PsypactConfig
from common_lambdas import config as config_module
from handlers.application_configuration import get_application_configuration
from moto import mock_aws

COMPACT = 'psypact'
_PATH = '/v1/compacts/{compact}/provider-users/applications/configuration'


@mock_aws
class TestApplicationConfiguration(TestCase):
    def setUp(self):  # noqa: N801 invalid-name
        os.environ.update(
            {
                'AWS_DEFAULT_REGION': 'us-east-1',
                'AWS_REGION': 'us-east-1',
                'ALLOWED_ORIGINS': '["https://example.com"]',
                'ENVIRONMENT_NAME': 'test',
                'COMPACT_CONFIGURATION_TABLE_NAME': 'compact-configuration',
                'DEBUG': 'false',
            }
        )
        boto3.client('dynamodb', region_name='us-east-1').create_table(
            TableName='compact-configuration',
            BillingMode='PAY_PER_REQUEST',
            AttributeDefinitions=[
                {'AttributeName': 'pk', 'AttributeType': 'S'},
                {'AttributeName': 'sk', 'AttributeType': 'S'},
            ],
            KeySchema=[
                {'AttributeName': 'pk', 'KeyType': 'HASH'},
                {'AttributeName': 'sk', 'KeyType': 'RANGE'},
            ],
        )
        self.config = PsypactConfig()
        config_module.config = self.config
        self.config.__dict__.pop('compact_configuration_table', None)
        self.context = MagicMock(name='MockLambdaContext', spec=LambdaContext)
        self.table = self.config.compact_configuration_table

    def _put_fields(self, fields=None):
        item = {'pk': f'{COMPACT}#CONFIGURATION', 'sk': f'{COMPACT}#CONFIGURATION'}
        if fields is not None:
            item['paymentProcessorPublicFields'] = fields
        self.table.put_item(Item=item)

    def _event(self, *, claim_compact=COMPACT, path_compact=COMPACT):
        return {
            'httpMethod': 'GET',
            'resource': _PATH,
            'headers': {'Origin': 'https://example.com'},
            'requestContext': {
                'resourcePath': _PATH,
                'authorizer': {
                    'claims': {
                        'sub': 'applicant-sub',
                        'custom:compact': claim_compact,
                        'custom:providerId': 'provider-1',
                    }
                },
            },
            'pathParameters': {'compact': path_compact},
        }

    def test_returns_fees_sandbox_flag_and_public_fields(self):
        self._put_fields({'apiLoginId': 'login-1', 'publicClientKey': 'client-1'})

        response = get_application_configuration(self._event(), self.context)

        self.assertEqual(200, response['statusCode'])
        body = json.loads(response['body'])
        self.assertEqual(
            [
                {'applicationType': 'apit', 'amount': 200},
                {'applicationType': 'tap', 'amount': 125},
            ],
            body['applicationFees'],
        )
        self.assertTrue(body['isSandbox'])
        self.assertEqual(
            {'apiLoginId': 'login-1', 'publicClientKey': 'client-1'},
            body['paymentProcessorPublicFields'],
        )
        self.assertNotIn('transactionKey', json.dumps(body))

    def test_production_is_not_sandbox(self):
        self._put_fields({'apiLoginId': 'login-1', 'publicClientKey': 'client-1'})
        os.environ['ENVIRONMENT_NAME'] = 'prod'
        self.config = PsypactConfig()
        config_module.config = self.config

        response = get_application_configuration(self._event(), self.context)

        self.assertFalse(json.loads(response['body'])['isSandbox'])

    def test_missing_public_fields_require_an_upload(self):
        self._put_fields()

        response = get_application_configuration(self._event(), self.context)

        self.assertEqual(400, response['statusCode'])
        self.assertEqual(
            'Sandbox payment credentials have to be uploaded first.',
            json.loads(response['body'])['message'],
        )

    def test_another_compact_is_forbidden(self):
        self._put_fields({'apiLoginId': 'login-1', 'publicClientKey': 'client-1'})

        response = get_application_configuration(self._event(claim_compact='aslp'), self.context)

        self.assertEqual(403, response['statusCode'])
