import json
import os
from unittest import TestCase
from unittest.mock import MagicMock, patch
from uuid import UUID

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
from boto3.dynamodb.types import TypeSerializer
from cc_common.applicants.application_transition_service import TransitionResult
from cc_common.psypact_config import PsypactConfig
from common_lambdas import config as config_module
from common_lambdas.exceptions import CCFailedTransactionException
from handlers.application_payment import post_application_payment
from moto import mock_aws

COMPACT = 'psypact'
PROVIDER_ID = 'provider-1'
APPLICATION_ID = 'app-1'
_PAYMENT = '/v1/compacts/{compact}/provider-users/applications/{applicationId}/payment'
_SERIALIZER = TypeSerializer()
_CARD = {
    'orderInformation': {
        'opaqueData': {'dataDescriptor': 'COMMON.ACCEPT.INAPP.PAYMENT', 'dataValue': 'nonce'},
    },
}


def _result(request_id: str, *, pending: bool = False) -> TransitionResult:
    return TransitionResult(
        application_id=APPLICATION_ID,
        request_id=request_id,
        pending=pending,
        accepted=True,
        status='staff-review',
        expected_status='staff-review' if pending else None,
    )


@mock_aws
class TestApplicationPayment(TestCase):
    def setUp(self):  # noqa: N801 invalid-name
        os.environ.update(
            {
                'AWS_DEFAULT_REGION': 'us-east-1',
                'AWS_REGION': 'us-east-1',
                'ALLOWED_ORIGINS': '["https://example.com"]',
                'ENVIRONMENT_NAME': 'test',
                'APPLICATION_TABLE_NAME': 'applications',
                'DEBUG': 'false',
            }
        )
        boto3.client('dynamodb', region_name='us-east-1').create_table(
            TableName='applications',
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
        self.config.__dict__.pop('dynamodb_client', None)
        self.config.__dict__.pop('application_client', None)
        self.config.transaction_client = MagicMock()
        self.config.application_transition_service = MagicMock()
        self.config.application_transition_service.submit_or_transition.return_value = _result('req-1')
        self.context = MagicMock(name='MockLambdaContext', spec=LambdaContext)

    def _put(self, *, types=None, compensated=None, state_name='Started', payment=None, provider_id=PROVIDER_ID):
        item = {
            'pk': f'{COMPACT}#APPLICATION#{APPLICATION_ID}',
            'sk': 'APPLICATION',
            'compact': COMPACT,
            'applicationId': APPLICATION_ID,
            'providerId': provider_id,
            'types': types if types is not None else ['apit'],
            'stateName': state_name,
            'status': 'started',
            'version': 1,
        }
        if compensated is not None:
            item['paymentCompensated'] = compensated
        if payment is not None:
            item['authorizationPayment'] = payment
        self.config.dynamodb_client.put_item(
            TableName='applications',
            Item={key: _SERIALIZER.serialize(value) for key, value in item.items()},
        )

    def _event(self, body=None, *, provider_id=PROVIDER_ID, compact=COMPACT, sub='applicant-sub'):
        event = {
            'httpMethod': 'POST',
            'resource': _PAYMENT,
            'headers': {'Content-Type': 'application/json', 'Origin': 'https://example.com'},
            'requestContext': {
                'resourcePath': _PAYMENT,
                'authorizer': {
                    'claims': {
                        'sub': sub,
                        'custom:compact': compact,
                        'custom:providerId': provider_id,
                    }
                },
            },
            'pathParameters': {'compact': COMPACT, 'applicationId': APPLICATION_ID},
        }
        if sub is None:
            del event['requestContext']['authorizer']['claims']['sub']
        if body is not None:
            event['body'] = json.dumps(body)
        return event

    def _post(self, body, **kwargs):
        return post_application_payment(self._event(body, **kwargs), self.context)

    def _stored_payment(self):
        return self.config.application_client.get_application(COMPACT, APPLICATION_ID)['authorizationPayment']

    def test_apit_charge_is_stored_and_submitted(self):
        self._put()
        with patch('handlers.application_payment.PurchaseClient') as purchase_cls:
            purchase = purchase_cls.return_value
            purchase.process_prepared_charge.return_value = {
                'transactionId': 'txn-1',
                'submitTimeUTC': '2026-06-01T00:00:00+00:00',
            }
            response = self._post({**_CARD, 'requestId': 'req-1'})

        self.assertEqual(200, response['statusCode'])
        body = json.loads(response['body'])
        self.assertEqual('txn-1', body['authorizationPayment']['transactionId'])
        self.assertEqual('200.00', body['authorizationPayment']['amount'])
        self.assertEqual(['apit'], body['authorizationPayment']['paidTypes'])
        purchase.process_prepared_charge.assert_called_once()
        compact, _order, amount, line_items, description = purchase.process_prepared_charge.call_args.args
        self.assertEqual(COMPACT, compact)
        self.assertEqual('200.00', amount)
        self.assertEqual(['auth:apit'], [item['itemId'] for item in line_items])
        self.assertEqual(f'LICENSEE#{PROVIDER_ID}#APPLICATION#{APPLICATION_ID}#', description)
        self.config.transaction_client.store_unsettled_transaction.assert_called_once_with(
            compact=COMPACT,
            transaction_id='txn-1',
            transaction_date='2026-06-01T00:00:00+00:00',
            licensee_id=PROVIDER_ID,
            application_id=APPLICATION_ID,
        )
        submit = self.config.application_transition_service.submit_or_transition
        self.assertEqual('req-1', submit.call_args.args[4])
        self.assertEqual('SUBMIT', submit.call_args.args[3].value)

    def test_tap_and_both_types_use_their_fees(self):
        cases = (
            (['tap'], None, '125.00', ['auth:tap']),
            (['apit', 'tap'], None, '325.00', ['auth:apit', 'auth:tap']),
            (['apit', 'tap'], ['tap'], '200.00', ['auth:apit']),
        )
        for types, compensated, amount, item_ids in cases:
            self._put(types=types, compensated=compensated)
            with patch('handlers.application_payment.PurchaseClient') as purchase_cls:
                purchase = purchase_cls.return_value
                purchase.process_prepared_charge.return_value = {
                    'transactionId': 'txn-1',
                    'submitTimeUTC': '2026-06-01T00:00:00+00:00',
                }
                response = self._post({**_CARD, 'requestId': 'req-1'})
            self.assertEqual(200, response['statusCode'], msg=response.get('body'))
            _compact, _order, charged, line_items, _description = purchase.process_prepared_charge.call_args.args
            self.assertEqual(amount, charged)
            self.assertEqual(item_ids, [item['itemId'] for item in line_items])

    def test_a_compensated_application_submits_without_a_card(self):
        self._put(compensated=['apit'])
        with patch('handlers.application_payment.PurchaseClient') as purchase_cls:
            response = self._post({'requestId': 'req-1'})

        self.assertEqual(200, response['statusCode'])
        purchase_cls.assert_not_called()
        payment = self._stored_payment()
        self.assertNotIn('transactionId', payment)
        self.assertEqual('0.00', payment['amount'])
        self.assertEqual([], payment['paidTypes'])
        self.assertEqual(['apit'], payment['compensatedTypes'])
        self.config.application_transition_service.submit_or_transition.assert_called_once()

    def test_a_pending_submit_returns_202(self):
        self._put(compensated=['apit'])
        self.config.application_transition_service.submit_or_transition.return_value = _result('req-1', pending=True)

        response = self._post({'requestId': 'req-1'})

        self.assertEqual(202, response['statusCode'])
        body = json.loads(response['body'])
        self.assertTrue(body['pending'])
        self.assertEqual('staff-review', body['expectedStatus'])
        self.assertEqual('req-1', body['requestId'])

    def test_a_failed_card_does_not_submit(self):
        self._put()
        with patch('handlers.application_payment.PurchaseClient') as purchase_cls:
            purchase_cls.return_value.process_prepared_charge.side_effect = CCFailedTransactionException(
                'card declined'
            )
            response = self._post({**_CARD, 'requestId': 'req-1'})

        self.assertEqual(400, response['statusCode'])
        self.assertIn('card declined', json.loads(response['body'])['message'])
        self.config.application_transition_service.submit_or_transition.assert_not_called()
        stored = self.config.application_client.get_application(COMPACT, APPLICATION_ID)
        self.assertIsNone(stored.get('authorizationPayment'))

    def test_a_dynamo_failure_after_the_charge_voids_it(self):
        self._put()
        self.config.application_client.record_authorization_payment = MagicMock(side_effect=RuntimeError('dynamo down'))
        with patch('handlers.application_payment.PurchaseClient') as purchase_cls:
            purchase = purchase_cls.return_value
            purchase.process_prepared_charge.return_value = {
                'transactionId': 'txn-1',
                'submitTimeUTC': '2026-06-01T00:00:00+00:00',
            }
            purchase.void_privilege_purchase_transaction.side_effect = RuntimeError('void failed')
            try:
                self._post({**_CARD, 'requestId': 'req-1'})
            except RuntimeError as error:
                self.assertEqual('dynamo down', str(error))
            else:
                self.fail('dynamo failure was swallowed')
        purchase.void_privilege_purchase_transaction.assert_called_once_with(COMPACT, {'transactionId': 'txn-1'})
        self.config.application_transition_service.submit_or_transition.assert_not_called()

    def test_a_stored_receipt_is_not_charged_again(self):
        self._put()
        receipt = {
            'transactionId': 'txn-1',
            'paidAt': '2026-06-01T00:00:00+00:00',
            'amount': '200.00',
            'paidTypes': ['apit'],
            'compensatedTypes': [],
        }
        self.config.application_client.record_authorization_payment(COMPACT, APPLICATION_ID, receipt)
        self.config.application_transition_service.submit_or_transition.side_effect = [
            RuntimeError('workflow'),
            _result('req-1'),
        ]
        with patch('handlers.application_payment.PurchaseClient') as purchase_cls:
            try:
                self._post({**_CARD, 'requestId': 'req-1'})
            except RuntimeError:
                pass
            response = self._post({**_CARD, 'requestId': 'req-1'})

        self.assertEqual(200, response['statusCode'])
        purchase_cls.assert_not_called()
        self.assertEqual('txn-1', self._stored_payment()['transactionId'])
        self.assertEqual(2, self.config.application_transition_service.submit_or_transition.call_count)

    def test_a_workflow_failure_after_the_charge_keeps_the_receipt(self):
        self._put()
        self.config.application_transition_service.submit_or_transition.side_effect = RuntimeError('workflow')
        with patch('handlers.application_payment.PurchaseClient') as purchase_cls:
            purchase = purchase_cls.return_value
            purchase.process_prepared_charge.return_value = {
                'transactionId': 'txn-kept',
                'submitTimeUTC': '2026-06-01T00:00:00+00:00',
            }
            try:
                self._post({**_CARD, 'requestId': 'req-1'})
            except RuntimeError as error:
                self.assertEqual('workflow', str(error))
            else:
                self.fail('workflow failure was swallowed')
        purchase.void_privilege_purchase_transaction.assert_not_called()
        self.assertEqual('txn-kept', self._stored_payment()['transactionId'])

    def test_a_card_is_required_when_a_fee_is_due(self):
        self._put()
        response = self._post({'requestId': 'req-1'})
        self.assertEqual(400, response['statusCode'])
        self.assertIn('Card', json.loads(response['body'])['message'])
        self.config.application_transition_service.submit_or_transition.assert_not_called()

    def test_payment_is_limited_to_the_owner_and_a_started_application(self):
        self._put()
        missing = post_application_payment(
            self._event({**_CARD, 'requestId': 'req-1'}, provider_id=PROVIDER_ID)
            | {'pathParameters': {'compact': COMPACT, 'applicationId': 'missing'}},
            self.context,
        )
        self.assertEqual(404, missing['statusCode'])
        other = self._post({**_CARD, 'requestId': 'req-1'}, provider_id='someone-else')
        self.assertEqual(403, other['statusCode'])
        mismatch = self._post({**_CARD, 'requestId': 'req-1'}, compact='aslp')
        self.assertEqual(403, mismatch['statusCode'])
        self._put(state_name='StaffReview')
        started = self._post({**_CARD, 'requestId': 'req-1'})
        self.assertEqual(400, started['statusCode'])
        self.assertIn('started', json.loads(started['body'])['message'])
        anonymous = self._post({**_CARD, 'requestId': 'req-1'}, sub=None)
        self.assertEqual(400, anonymous['statusCode'])

    def test_a_generated_request_id_is_sent_to_submit(self):
        self._put(compensated=['apit'])
        response = self._post({})
        self.assertEqual(200, response['statusCode'])
        request_id = self.config.application_transition_service.submit_or_transition.call_args.args[4]
        UUID(request_id)

    def test_entry_binds_runtime_and_calls_the_handler(self):
        with (
            patch('cc_common.runtime.bind_psypact_schemas_and_config') as bind,
            patch('handlers.application_payment.post_application_payment', return_value={'ok': True}) as handler,
        ):
            from post_application_payment import post_application_payment as entry

            self.assertEqual({'ok': True}, entry({}, None))
        bind.assert_called_once()
        handler.assert_called_once()
