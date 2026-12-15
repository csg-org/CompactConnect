"""Sandbox Accept.js nonce for an application payment.

Reads the public merchant fields from the compact configuration table. Those fields
are not on the public compact response, and PsyPACT does not serve the privilege
options route. This does not upload payment credentials.
"""

import json
import os
from uuid import uuid4

import boto3
import requests
from smoke_common import SmokeTestFailureException, logger

_TEST_CARD = '4111111111111111'
_CONTAINER_URL = 'https://apitest.authorize.net/xml/v1/request.api'
_MISSING_CREDENTIALS = (
    'Sandbox payment credentials have to be uploaded before application payment smoke tests can run.'
)


def sandbox_opaque_data(compact: str) -> dict:
    """Return opaqueData for the Authorize.net sandbox test card."""
    table_name = os.environ.get('CC_TEST_COMPACT_CONFIGURATION_DYNAMO_TABLE_NAME', '').strip()
    if not table_name:
        raise SmokeTestFailureException(_MISSING_CREDENTIALS)
    item = (
        boto3.resource('dynamodb')
        .Table(table_name)
        .get_item(Key={'pk': f'{compact}#CONFIGURATION', 'sk': f'{compact}#CONFIGURATION'})
        .get('Item')
    )
    fields = (item or {}).get('paymentProcessorPublicFields') or {}
    api_login_id = fields.get('apiLoginId')
    public_client_key = fields.get('publicClientKey')
    if not api_login_id or not public_client_key:
        raise SmokeTestFailureException(_MISSING_CREDENTIALS)

    request_data = {
        'securePaymentContainerRequest': {
            'merchantAuthentication': {
                'name': api_login_id,
                'clientKey': public_client_key,
            },
            'refId': '12345',
            'data': {
                'type': 'TOKEN',
                'id': str(uuid4()),
                'token': {
                    'cardNumber': _TEST_CARD,
                    'expirationDate': '122030',
                    'cardCode': '900',
                    'fullName': 'SmokeTest User',
                },
            },
        }
    }
    response = requests.post(
        _CONTAINER_URL,
        json=request_data,
        headers={'Content-Type': 'application/json'},
        timeout=30,
    )
    if response.status_code != 200:
        raise SmokeTestFailureException(
            f'Failed to generate payment nonce: {response.status_code} - {response.text}'
        )
    response_data = json.loads(response.content.decode('utf-8-sig'))
    opaque_data = response_data.get('opaqueData')
    if not opaque_data:
        raise SmokeTestFailureException(f'No opaqueData in response: {response_data}')
    logger.info('Generated application payment nonce')
    return opaque_data
