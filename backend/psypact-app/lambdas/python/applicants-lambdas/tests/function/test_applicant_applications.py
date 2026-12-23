import json
import os
from unittest.mock import MagicMock

import applicant_applications
import boto3
from cc_common.applicants.application_state import SectionName, StateName
from cc_common.applicants.application_transition_service import ApplicationTransitionService
from cc_common.applicants.application_workflow_client import ApplicationWorkflowClient
from cc_common.applicants.attestation_seed import seed_application_attestations
from cc_common.runtime import install
from common_lambdas.exceptions import CCConflictException
from moto import mock_aws

from tests import TstLambdas

COMPACT = 'psypact'
PROVIDER_ID = 'provider-1'
STATE_MACHINE_ARN = 'arn:aws:states:us-east-1:000000000000:stateMachine:ApplicationWorkflow'
_APPLICATIONS = '/v1/compacts/{compact}/provider-users/applications'
_APPLICATION = _APPLICATIONS + '/{applicationId}'
_DOCUMENTS = _APPLICATION + '/documents'
_DOCUMENT = _DOCUMENTS + '/{documentId}'
_SUBMIT = _APPLICATION + '/submit'
_RESUBMIT = _APPLICATION + '/resubmit'
_HIDDEN = ('taskToken', 'taskTokenHash', 'executionArn', 'pendingAction', 'reopenLock', 'stateName')


def _event(method: str, resource: str, path: dict, body=None, provider_id: str = PROVIDER_ID, compact: str = COMPACT):
    event = {
        'httpMethod': method,
        'resource': resource,
        'headers': {'Content-Type': 'application/json', 'Origin': 'https://example.com'},
        'requestContext': {
            'resourcePath': resource,
            'authorizer': {
                'claims': {
                    'sub': 'applicant-sub',
                    'custom:compact': compact,
                    'custom:providerId': provider_id,
                }
            },
        },
        'pathParameters': path,
    }
    if body is not None:
        event['body'] = json.dumps(body)
    return event


@mock_aws
class TestApplicantApplications(TstLambdas):
    def setUp(self):  # noqa: N801 invalid-name
        super().setUp()
        os.environ.update(
            {
                'AWS_REGION': 'us-east-1',
                'ALLOWED_ORIGINS': '["https://example.com"]',
                'APPLICATION_STATE_MACHINE_ARN': STATE_MACHINE_ARN,
                'APPLICATION_SCHEDULE_GROUP_NAME': 'application-schedules',
                'APPLICATION_EXPIRY_FUNCTION_ARN': 'arn:aws:lambda:us-east-1:000000000000:function:expiry',
                'APPLICATION_SCHEDULER_ROLE_ARN': 'arn:aws:iam::000000000000:role/scheduler',
                'PROVIDER_USER_BUCKET_NAME': 'provider-users-bucket',
            }
        )
        install()
        from common_lambdas import config as config_module

        self.config = config_module.config
        # Creating an application copies the current attestation text, which lives in this table.
        seed_application_attestations(COMPACT)
        for name in (
            'allowed_origins',
            'dynamodb_client',
            'application_client',
            'application_table',
            'stepfunctions_client',
            'application_workflow_client',
            'application_transition_service',
            'compact_configuration_client',
            'compact_configuration_table',
        ):
            self.config.__dict__.pop(name, None)
        boto3.client('dynamodb').create_table(
            TableName=os.environ['APPLICATION_TABLE_NAME'],
            BillingMode='PAY_PER_REQUEST',
            AttributeDefinitions=[
                {'AttributeName': 'pk', 'AttributeType': 'S'},
                {'AttributeName': 'sk', 'AttributeType': 'S'},
                {'AttributeName': 'applicantGSIPK', 'AttributeType': 'S'},
                {'AttributeName': 'applicantGSISK', 'AttributeType': 'S'},
            ],
            KeySchema=[
                {'AttributeName': 'pk', 'KeyType': 'HASH'},
                {'AttributeName': 'sk', 'KeyType': 'RANGE'},
            ],
            GlobalSecondaryIndexes=[
                {
                    'IndexName': 'applicantGSI',
                    'KeySchema': [
                        {'AttributeName': 'applicantGSIPK', 'KeyType': 'HASH'},
                        {'AttributeName': 'applicantGSISK', 'KeyType': 'RANGE'},
                    ],
                    'Projection': {'ProjectionType': 'ALL'},
                },
            ],
        )
        boto3.client('s3').create_bucket(Bucket=os.environ['PROVIDER_USER_BUCKET_NAME'])
        self.entered = 0
        self.enter_on_start = True
        self.advance_on_callback = True
        self.schedules = []
        self.sfn = MagicMock()
        self.sfn.start_execution.side_effect = self._on_start
        self.sfn.send_task_success.side_effect = self._on_success
        self.workflow = ApplicationWorkflowClient(STATE_MACHINE_ARN, self.sfn)
        self.config.application_transition_service = ApplicationTransitionService(
            self.config,
            workflow_client=self.workflow,
            schedule_creator=self._record_schedule,
            sleeper=lambda _seconds: None,
            poll_timeout_seconds=0,
            backoff_seconds=0,
        )

    def test_create_returns_the_application_without_workflow_internals(self):
        response = self._call('POST', _APPLICATIONS, {'compact': COMPACT}, {'types': ['apit'], 'isRenewal': False})

        self.assertEqual(200, response['statusCode'])
        body = json.loads(response['body'])
        self.assertEqual(['apit'], body['types'])
        self.assertFalse(body['isRenewal'])
        self.assertEqual('started', body['status'])
        self.assertEqual([{'applicationType': 'apit'}], body['homeState']['applicationTypes'])
        self.assertEqual('incomplete', body['homeState']['calculatedSectionStatusForApplicant'])
        self.assertIn('calculatedSectionStatusForApplicant', body['personalInformation'])
        self._assert_public(body)
        self.assertEqual(body['id'], self.schedules[0]['application_id'])

    def test_create_returns_202_when_the_execution_has_not_entered_a_state(self):
        self.enter_on_start = False

        response = self._call('POST', _APPLICATIONS, {'compact': COMPACT}, {'types': ['tap'], 'isRenewal': True})

        self.assertEqual(202, response['statusCode'])
        body = json.loads(response['body'])
        self.assertTrue(body['pending'])
        self.assertEqual('started', body['expectedStatus'])
        self.assertTrue(body['id'])
        self._assert_public(body)

    def test_list_returns_only_the_callers_applications(self):
        own = self._create()
        self._call(
            'PATCH',
            _APPLICATION,
            {'compact': COMPACT, 'applicationId': own['id']},
            {'personalInformation': {'firstName': 'Ada'}},
        )
        self._call(
            'POST',
            _APPLICATIONS,
            {'compact': COMPACT},
            {'types': ['tap'], 'isRenewal': True},
            provider_id='someone-else',
        )

        response = self._call('GET', _APPLICATIONS, {'compact': COMPACT})

        self.assertEqual(200, response['statusCode'])
        body = json.loads(response['body'])
        self.assertEqual([own['id']], [item['id'] for item in body['items']])
        listed = body['items'][0]
        self.assertEqual('Ada', listed['personalInformation']['firstName'])
        self.assertEqual('started', listed['status'])
        self.assertNotIn('providerId', listed)
        self.assertNotIn('stateName', listed)
        self._assert_public(listed)
        self.assertEqual(100, body['pagination']['pageSize'])
        self.assertIsNone(body['pagination']['lastKey'])

    def test_list_paginates_with_last_key(self):
        first = self._create()
        second = self._create()

        page = self._call('GET', _APPLICATIONS, {'compact': COMPACT}, query={'pageSize': '1'})

        self.assertEqual(200, page['statusCode'])
        body = json.loads(page['body'])
        self.assertEqual(1, len(body['items']))
        self.assertIsNotNone(body['pagination']['lastKey'])

        next_page = self._call(
            'GET',
            _APPLICATIONS,
            {'compact': COMPACT},
            query={'pageSize': '1', 'lastKey': body['pagination']['lastKey']},
        )
        self.assertEqual(200, next_page['statusCode'])
        rest = json.loads(next_page['body'])
        self.assertEqual(1, len(rest['items']))
        self.assertIsNone(rest['pagination']['lastKey'])
        self.assertEqual({first['id'], second['id']}, {body['items'][0]['id'], rest['items'][0]['id']})

    def test_get_is_limited_to_the_owning_practitioner(self):
        created = self._create()

        own = self._call('GET', _APPLICATION, {'compact': COMPACT, 'applicationId': created['id']})
        other = self._call(
            'GET',
            _APPLICATION,
            {'compact': COMPACT, 'applicationId': created['id']},
            provider_id='someone-else',
        )
        missing = self._call('GET', _APPLICATION, {'compact': COMPACT, 'applicationId': 'missing-application'})

        self.assertEqual(200, own['statusCode'])
        self.assertEqual(created['id'], json.loads(own['body'])['id'])
        self._assert_public(json.loads(own['body']))
        self.assertEqual(403, other['statusCode'])
        self.assertEqual(404, missing['statusCode'])

    def test_patch_merges_included_sections_and_conflicts_return_409(self):
        created = self._create()
        application_id = created['id']
        path = {'compact': COMPACT, 'applicationId': application_id}

        first = self._call(
            'PATCH',
            _APPLICATION,
            path,
            {
                'personalInformation': {'firstName': 'Ada'},
                'education': {'institution': 'Example', 'accreditingContact': {'name': 'Ada', 'email': 'a@b'}},
            },
        )
        second = self._call(
            'PATCH',
            _APPLICATION,
            path,
            {
                'personalInformation': {'lastName': 'Lovelace'},
                'education': {'accreditingContact': {'name': 'Grace'}},
            },
        )

        self.assertEqual(200, first['statusCode'])
        self.assertEqual(200, second['statusCode'])
        merged = json.loads(second['body'])
        self.assertEqual('Ada', merged['personalInformation']['firstName'])
        self.assertEqual('Lovelace', merged['personalInformation']['lastName'])
        self.assertEqual('Example', merged['education']['institution'])
        self.assertEqual('Grace', merged['education']['accreditingContact']['name'])
        self.assertEqual('a@b', merged['education']['accreditingContact']['email'])
        self.assertIn('calculatedSectionStatusForApplicant', merged['personalInformation'])
        self._assert_public(merged)

        cleared = self._call('PATCH', _APPLICATION, path, {'personalInformation': {}})
        self.assertEqual(200, cleared['statusCode'])
        cleared_body = json.loads(cleared['body'])
        self.assertNotIn('firstName', cleared_body['personalInformation'])
        self.assertEqual('Example', cleared_body['education']['institution'])

        self._enter(StateName.STAFF_REVIEW, application_id)
        conflict = self._call('PATCH', _APPLICATION, path, {'personalInformation': {'firstName': 'Augusta'}})

        self.assertEqual(409, conflict['statusCode'])
        self.assertIn('message', json.loads(conflict['body']))
        unknown = self._call('PATCH', _APPLICATION, path, {'notASection': {'firstName': 'Ada'}})
        self.assertEqual(400, unknown['statusCode'])

    def test_document_upload_stores_the_key_and_reads_return_download_uris(self):
        created = self._create()
        application_id = created['id']
        path = {'compact': COMPACT, 'applicationId': application_id}

        rejected = self._call('POST', _DOCUMENTS, path, {'section': 'conductHistory', 'fileNames': ['notes.guff']})
        self.assertEqual(400, rejected['statusCode'])
        missing_type = self._call('POST', _DOCUMENTS, path, {'section': 'homeState', 'fileNames': ['orders.png']})
        self.assertEqual(400, missing_type['statusCode'])

        other = self._call(
            'POST',
            _DOCUMENTS,
            path,
            {'section': 'conductHistory', 'fileNames': ['notes.pdf']},
            provider_id='someone-else',
        )
        self.assertEqual(403, other['statusCode'])

        self._enter(StateName.STAFF_REVIEW, application_id)
        locked = self._call('POST', _DOCUMENTS, path, {'section': 'education', 'fileNames': ['transcript.pdf']})
        self.assertEqual(400, locked['statusCode'])
        self._enter(StateName.STARTED, application_id)

        unsaved = self._call(
            'POST',
            _DOCUMENTS,
            path,
            {'section': 'homeState', 'applicationType': 'tap', 'fileNames': ['orders.png']},
        )
        self.assertEqual(400, unsaved['statusCode'])
        self.assertIn('Save the tap', json.loads(unsaved['body'])['message'])
        seeded = self._call(
            'POST',
            _DOCUMENTS,
            path,
            {'section': 'homeState', 'applicationType': 'apit', 'fileNames': ['orders.png']},
        )
        self.assertEqual(200, seeded['statusCode'], seeded['body'])
        seeded_id = json.loads(seeded['body'])['documents'][0]['documentId']
        removed_seed = self._call('DELETE', _DOCUMENT, {**path, 'documentId': seeded_id})
        self.assertEqual(200, removed_seed['statusCode'], removed_seed['body'])

        presigned = self._call(
            'POST',
            _DOCUMENTS,
            path,
            {'section': 'conductHistory', 'fileNames': ['explanation.pdf']},
        )
        self.assertEqual(200, presigned['statusCode'], presigned['body'])
        uploaded = json.loads(presigned['body'])['documents'][0]
        self.assertEqual('explanation.pdf', uploaded['filename'])
        self.assertIn('/conductHistory/', uploaded['s3Key'])
        self.assertTrue(uploaded['documentId'])
        self.assertTrue(uploaded['upload']['url'])
        stored = self.config.application_client.get_snapshot(COMPACT, application_id)
        conduct_data = stored.sections[SectionName.CONDUCT_HISTORY].get('data') or {}
        self.assertEqual(uploaded['s3Key'], conduct_data['documents'][0]['s3Key'])
        self.assertNotIn('sizeBytes', conduct_data['documents'][0])

        noted = self._call(
            'PATCH',
            _APPLICATION,
            path,
            {
                'conductHistory': {
                    'notes': 'No conduct history to report',
                    'documents': [{'filename': 'forged.pdf', 's3Key': 'compact/other', 'documentId': 'forged'}],
                }
            },
        )
        self.assertEqual(200, noted['statusCode'], noted['body'])
        body = json.loads(noted['body'])
        self.assertEqual('No conduct history to report', body['conductHistory']['notes'])
        self.assertEqual(uploaded['documentId'], body['conductHistory']['documents'][0]['documentId'])
        self.assertNotIn('s3Key', json.dumps(body))
        self.assertIn('downloadUri', body['conductHistory']['documents'][0])

        saved_home = self._call(
            'PATCH',
            _APPLICATION,
            path,
            {
                'homeState': {
                    'applicationTypes': [
                        {'applicationType': 'apit', 'state': 'co'},
                        {'applicationType': 'tap', 'state': 'ut'},
                    ]
                }
            },
        )
        self.assertEqual(200, saved_home['statusCode'], saved_home['body'])
        for application_type, count in (('apit', 6), ('tap', 4)):
            home = self._call(
                'POST',
                _DOCUMENTS,
                path,
                {
                    'section': 'homeState',
                    'applicationType': application_type,
                    'fileNames': [f'{application_type}-{index}.png' for index in range(count)],
                },
            )
            self.assertEqual(200, home['statusCode'], home['body'])
        listed = self._call('GET', _APPLICATION, path)
        listed_body = json.loads(listed['body'])
        military = listed_body['homeState']['applicationTypes']
        self.assertEqual(6, len(military[0]['militaryDocuments']))
        self.assertEqual(4, len(military[1]['militaryDocuments']))
        self.assertIn('/homeState/apit/', military[0]['militaryDocuments'][0]['downloadUri'])
        extra = self._call(
            'POST',
            _DOCUMENTS,
            path,
            {'section': 'homeState', 'applicationType': 'apit', 'fileNames': ['another.png']},
        )
        self.assertEqual(400, extra['statusCode'])
        self.assertIn('already has 10', json.loads(extra['body'])['message'])

        dropped = self._call(
            'PATCH',
            _APPLICATION,
            path,
            {'homeState': {'applicationTypes': [{'applicationType': 'apit', 'state': 'ny'}]}},
        )
        self.assertEqual(400, dropped['statusCode'])
        self.assertIn('tap', json.loads(dropped['body'])['message'])
        emptied = self._call('PATCH', _APPLICATION, path, {'homeState': {}})
        self.assertEqual(400, emptied['statusCode'])
        self.assertIn('military documents', json.loads(emptied['body'])['message'])

        import staff_applications

        staff_event = _event('GET', '/v1/compacts/{compact}/staff-users/applications/{applicationId}', path)
        staff_event['requestContext']['authorizer']['claims'] = {'sub': 'staff-sub', 'scope': 'psypact/admin'}
        staff = staff_applications.staff_applications(staff_event, self.mock_context)
        self.assertEqual(200, staff['statusCode'], staff['body'])
        staff_body = json.loads(staff['body'])
        self.assertNotIn('s3Key', json.dumps(staff_body))
        self.assertIn('downloadUri', staff_body['conductHistory']['documents'][0])
        self.assertEqual('No conduct history to report', staff_body['conductHistory']['notes'])

        self._enter(StateName.STAFF_REVIEW, application_id)
        locked_delete = self._call('DELETE', _DOCUMENT, {**path, 'documentId': uploaded['documentId']})
        self.assertEqual(400, locked_delete['statusCode'])
        self._enter(StateName.STARTED, application_id)

        removed = self._call('DELETE', _DOCUMENT, {**path, 'documentId': uploaded['documentId']})
        self.assertEqual(200, removed['statusCode'], removed['body'])
        removed_body = json.loads(removed['body'])
        self.assertFalse(removed_body['conductHistory'].get('documents'))
        missing = self._call('DELETE', _DOCUMENT, {**path, 'documentId': uploaded['documentId']})
        self.assertEqual(404, missing['statusCode'])

    def test_submit_is_rejected(self):
        created = self._create()

        response = self._call(
            'POST',
            _SUBMIT,
            {'compact': COMPACT, 'applicationId': created['id']},
            {'requestId': 'req-applicant-1'},
        )

        self.assertEqual(400, response['statusCode'])
        self.assertIn('payment', json.loads(response['body'])['message'])
        self.sfn.send_task_success.assert_not_called()

    def test_resubmit_returns_the_review_status(self):
        created = self._create()
        application_id = created['id']
        self._enter(StateName.STAFF_REVIEW, application_id)
        self._enter(StateName.AWAITING_APPLICANT_FROM_FIRST, application_id)

        response = self._call(
            'POST',
            _RESUBMIT,
            {'compact': COMPACT, 'applicationId': application_id},
            {'requestId': 'req-resubmit'},
        )

        self.assertEqual(200, response['statusCode'])
        body = json.loads(response['body'])
        self.assertEqual('first-review', body['status'])
        self._assert_public(body)
        output = json.loads(self.sfn.send_task_success.call_args.kwargs['output'])
        self.assertEqual('RESUBMIT', output['action'])
        self.assertEqual('req-resubmit', output['requestId'])

    def test_authorization_payment_is_recorded_once_while_started(self):
        created = self._create()
        application_id = created['id']
        payment = {
            'transactionId': 'txn-1',
            'paidAt': '2026-06-01T00:00:00+00:00',
            'amount': '200.00',
            'paidTypes': ['apit'],
            'compensatedTypes': [],
        }

        stored = self.config.application_client.record_authorization_payment(COMPACT, application_id, payment)
        again = self.config.application_client.record_authorization_payment(COMPACT, application_id, payment)

        self.assertEqual(payment, stored['authorizationPayment'])
        self.assertEqual('txn-1', again['authorizationPayment']['transactionId'])
        with self.assertRaises(CCConflictException):
            self.config.application_client.record_authorization_payment(
                COMPACT,
                application_id,
                {**payment, 'transactionId': 'txn-2'},
            )
        other = self._create()
        self._enter(StateName.STAFF_REVIEW, other['id'])
        with self.assertRaises(CCConflictException):
            self.config.application_client.record_authorization_payment(COMPACT, other['id'], payment)

    def test_create_rejects_an_invalid_body_and_a_different_compact(self):
        invalid = self._call('POST', _APPLICATIONS, {'compact': COMPACT}, {'types': [], 'isRenewal': False})
        mismatch = self._call(
            'POST',
            _APPLICATIONS,
            {'compact': 'aslp'},
            {'types': ['apit'], 'isRenewal': False},
            compact='psypact',
        )

        self.assertEqual(400, invalid['statusCode'])
        self.assertEqual(403, mismatch['statusCode'])

    def _create(self) -> dict:
        response = self._call('POST', _APPLICATIONS, {'compact': COMPACT}, {'types': ['apit'], 'isRenewal': False})
        self.assertEqual(200, response['statusCode'], msg=response['body'])
        return json.loads(response['body'])

    def _call(
        self,
        method: str,
        resource: str,
        path: dict,
        body=None,
        provider_id: str = PROVIDER_ID,
        compact: str = COMPACT,
        query: dict | None = None,
    ):
        event = _event(method, resource, path, body, provider_id=provider_id, compact=compact)
        if query is not None:
            event['queryStringParameters'] = query
        return applicant_applications.applicant_applications(event, self.mock_context)

    def _assert_public(self, body: dict) -> None:
        encoded = json.dumps(body)
        for field_name in _HIDDEN:
            self.assertNotIn(field_name, encoded)

    def _on_start(self, **kwargs):
        body = json.loads(kwargs['input'])
        if self.enter_on_start:
            self._enter(StateName.STARTED, body['applicationId'])
        return {'executionArn': self.workflow.execution_arn(body['compact'], body['applicationId'], body['generation'])}

    def _on_success(self, **kwargs):
        if self.advance_on_callback:
            output = json.loads(kwargs['output'])
            state_name = StateName.STAFF_REVIEW if output['action'] == 'SUBMIT' else StateName.FIRST_REVIEW
            self._enter(state_name, self._latest_application_id())
        return {}

    def _record_schedule(self, **kwargs) -> None:
        self.schedules.append(kwargs)

    def _latest_application_id(self) -> str:
        return self.schedules[-1]['application_id']

    def _enter(self, state_name: StateName, application_id: str) -> None:
        self.entered += 1
        self.config.application_client.enter_state(
            COMPACT,
            application_id,
            execution_arn=self.workflow.execution_arn(COMPACT, application_id, 1),
            state_name=state_name,
            entered_time=f'2026-11-06T00:01:{self.entered:02d}+00:00',
            task_token=f'token-{self.entered}',
        )
