"""
Integration tests for the CDR validation flow over real HTTP.

Unlike test_cdr_validation_events.py, nothing in the HTTP layer is patched: the handler talks to a small CDR look-alike
server running on localhost, so these tests check what actually goes over the wire (method, headers, body, how ids
are chunked) and how the real `requests` library behaves on throttling, server errors, rejected tokens, malformed
bodies and a service that is unreachable.
"""

import json
import threading
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch

from common_test.test_constants import (
    DEFAULT_COMPACT,
    DEFAULT_DATE_OF_UPDATE_TIMESTAMP,
    DEFAULT_PROVIDER_ID,
)
from moto import mock_aws

from . import TstFunction
from .test_cdr_validation_events import _cdr_entry, _cdr_not_found

TOKEN = 'integration-token'  # noqa: S105 hardcoded-password-string not a real secret


class _FakeCdrServer:
    """A CDR look-alike. `script` holds one callable per request, taken in order, to override the default answer."""

    def __init__(self):
        self.directory: dict[str, dict] = {}
        self.requests: list[dict] = []
        self.script: list = []
        self._lock = threading.Lock()
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):  # noqa: N802 invalid-function-name
                body = self.rfile.read(int(self.headers.get('Content-Length', 0))).decode()
                with outer._lock:  # noqa: SLF001 private-member-access
                    outer.requests.append(
                        {
                            'method': self.command,
                            'headers': {key.lower(): value for key, value in self.headers.items()},
                            'body': body,
                        }
                    )
                    override = outer.script.pop(0) if outer.script else None
                status, headers, payload = override(body) if override else outer.answer(body)
                data = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
                self.send_response(status)
                for key, value in headers.items():
                    self.send_header(key, value)
                self.send_header('Content-Length', str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *_args):
                pass

        self._server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        self.url = f'http://127.0.0.1:{self._server.server_address[1]}/practitioners'

    def answer(self, body: str):
        ids = json.loads(body)['ids'].split(',')
        practitioners = [self.directory.get(id_, _cdr_not_found(id_)) for id_ in ids]
        return 200, {'Content-Type': 'application/json'}, {'Practitioners': practitioners}

    def posted_ids(self) -> list[list[str]]:
        return [json.loads(request['body'])['ids'].split(',') for request in self.requests]

    def stop(self):
        self._server.shutdown()
        self._server.server_close()


@mock_aws
@patch('cc_common.config._Config.current_standard_datetime', datetime.fromisoformat(DEFAULT_DATE_OF_UPDATE_TIMESTAMP))
class TestCdrValidationOverHttp(TstFunction):
    def setUp(self):
        super().setUp()
        self.cdr = _FakeCdrServer()
        self.addCleanup(self.cdr.stop)
        self._start_patch('handlers.cdr_validation_events.is_feature_enabled', return_value=True)
        self._start_patch('cc_common.cdr_validation._get_cdr_token', return_value=TOKEN)
        self.sleep = self._start_patch('cc_common.cdr_validation.time.sleep')
        self.send_email = self._start_patch(
            'cc_common.email_service_client.EmailServiceClient.send_cdr_validation_failure_email'
        )
        self._set_env(CDR_VALIDATION_ENDPOINT=self.cdr.url, CDR_VALIDATION_BATCH_SIZE='50')

    def _start_patch(self, target, **kwargs):
        patcher = patch(target, **kwargs)
        mock = patcher.start()
        self.addCleanup(patcher.stop)
        return mock

    def _set_env(self, **values):
        patcher = patch.dict('os.environ', values)
        patcher.start()
        self.addCleanup(patcher.stop)

    @staticmethod
    def _provider_id(number: int) -> str:
        return f'0f6d1a3c-5b3e-4c35-9c52-a1f0b9d3c{number:03d}'

    def _put_license(self, number: int, rd_cred_id: str | None = None, **overrides):
        self.test_data_generator.put_default_license_record_in_provider_table(
            value_overrides={
                'jurisdiction': 'oh',
                'providerId': self._provider_id(number),
                'rdCredId': rd_cred_id or f'rd-{number}',
                **overrides,
            }
        )

    def _status(self, number: int) -> str | None:
        item = self.config.provider_table.get_item(
            Key={
                'pk': f'{DEFAULT_COMPACT}#PROVIDER#{self._provider_id(number)}',
                'sk': f'{DEFAULT_COMPACT}#PROVIDER#license/oh/diet#',
            }
        ).get('Item')
        return item.get('cdrValidationStatus')

    def _message(self, number: int):
        return {
            'messageId': str(number),
            'body': json.dumps(
                {
                    'detail': {
                        'compact': DEFAULT_COMPACT,
                        'jurisdiction': 'oh',
                        'providerId': self._provider_id(number),
                        'licenseTypeAbbreviation': 'diet',
                        'trigger': 'issuance',
                        'eventTime': DEFAULT_DATE_OF_UPDATE_TIMESTAMP,
                    }
                }
            ),
        }

    def _run(self, *numbers: int):
        from handlers.cdr_validation_events import cdr_validation_listener

        return cdr_validation_listener({'Records': [self._message(n) for n in numbers]}, self.mock_context)

    @staticmethod
    def _failed(resp) -> set[str]:
        return {failure['itemIdentifier'] for failure in resp['batchItemFailures']}

    def test_request_on_the_wire(self):
        self._put_license(1, 'rd-b')
        self._put_license(2, 'rd-a')
        self.cdr.directory.update({'rd-a': _cdr_entry('rd-a'), 'rd-b': _cdr_entry('rd-b')})

        resp = self._run(1, 2)

        self.assertEqual([], resp['batchItemFailures'])
        self.assertEqual(1, len(self.cdr.requests))
        request = self.cdr.requests[0]
        self.assertEqual('POST', request['method'])
        self.assertEqual(f'Bearer {TOKEN}', request['headers']['authorization'])
        self.assertEqual('application/json', request['headers']['content-type'])
        # the ids are one comma separated string, as in the working curl call
        self.assertEqual({'ids': 'rd-a,rd-b'}, json.loads(request['body']))
        self.assertEqual('VALID', self._status(1))
        self.assertEqual('VALID', self._status(2))
        self.send_email.assert_not_called()

    def test_ids_are_chunked_to_the_configured_batch_size_and_sent_once_each(self):
        self._set_env(CDR_VALIDATION_BATCH_SIZE='3')
        for number in range(1, 8):
            self._put_license(number)
            self.cdr.directory[f'rd-{number}'] = _cdr_entry(f'rd-{number}')
        # two licenses sharing a credential id add no extra id to the request
        self._put_license(8, 'rd-1')

        resp = self._run(*range(1, 9))

        self.assertEqual([], resp['batchItemFailures'])
        posted = self.cdr.posted_ids()
        self.assertEqual([3, 3, 1], sorted((len(ids) for ids in posted), reverse=True))
        flattened = [id_ for ids in posted for id_ in ids]
        self.assertCountEqual([f'rd-{n}' for n in range(1, 8)], flattened)
        for number in range(1, 9):
            self.assertEqual('VALID', self._status(number))

    def test_throttling_is_retried_honoring_retry_after(self):
        self._put_license(1)
        self.cdr.directory['rd-1'] = _cdr_entry('rd-1')
        self.cdr.script = [lambda _body: (429, {'Retry-After': '7'}, {'message': 'slow down'})]

        resp = self._run(1)

        self.assertEqual([], resp['batchItemFailures'])
        self.assertEqual(2, len(self.cdr.requests))
        self.sleep.assert_called_once_with(7)
        self.assertEqual('VALID', self._status(1))

    def test_a_server_that_keeps_failing_is_given_up_on_so_the_message_is_retried(self):
        self._put_license(1)
        self.cdr.script = [lambda _body: (503, {}, {})] * 5

        resp = self._run(1)

        self.assertEqual({'1'}, self._failed(resp))
        self.assertEqual(3, len(self.cdr.requests))
        self.assertIsNone(self._status(1))
        # an outage is never reported to the state as an invalid credential
        self.send_email.assert_not_called()

    def test_a_rejected_token_is_not_retried(self):
        self._put_license(1)
        self.cdr.script = [lambda _body: (401, {}, {'message': 'unauthorized'})]

        resp = self._run(1)

        self.assertEqual({'1'}, self._failed(resp))
        self.assertEqual(1, len(self.cdr.requests))
        self.send_email.assert_not_called()

    def test_a_chunk_that_cannot_be_looked_up_does_not_affect_the_others(self):
        self._set_env(CDR_VALIDATION_BATCH_SIZE='1')
        for number in (1, 2, 3):
            self._put_license(number)
            self.cdr.directory[f'rd-{number}'] = _cdr_entry(f'rd-{number}')

        default_answer = self.cdr.answer

        def answer_or_fail(body):
            if json.loads(body)['ids'] == 'rd-2':
                return 500, {}, {}
            return default_answer(body)

        self.cdr.answer = answer_or_fail

        resp = self._run(1, 2, 3)

        self.assertEqual({'2'}, self._failed(resp))
        self.assertEqual('VALID', self._status(1))
        self.assertIsNone(self._status(2))
        self.assertEqual('VALID', self._status(3))

    def test_a_malformed_body_is_treated_as_a_failed_lookup(self):
        self._put_license(1)
        self.cdr.script = [lambda _body: (200, {'Content-Type': 'application/json'}, b'<html>oops</html>')]

        resp = self._run(1)

        self.assertEqual({'1'}, self._failed(resp))
        self.assertIsNone(self._status(1))
        self.send_email.assert_not_called()

    def test_entries_for_ids_we_did_not_ask_about_are_ignored(self):
        self._put_license(1)
        self.cdr.directory['rd-1'] = _cdr_entry('rd-1')
        self.cdr.script = [
            lambda _body: (
                200,
                {'Content-Type': 'application/json'},
                {'Practitioners': [_cdr_entry('rd-1'), _cdr_entry('someone-else')]},
            )
        ]

        resp = self._run(1)

        self.assertEqual([], resp['batchItemFailures'])
        self.assertEqual('VALID', self._status(1))

    def test_an_unreachable_service_is_a_failed_lookup(self):
        self._put_license(1)
        self.cdr.stop()

        resp = self._run(1)

        self.assertEqual({'1'}, self._failed(resp))
        self.assertEqual(2, self.sleep.call_count)  # backed off between its 3 attempts
        self.send_email.assert_not_called()

    def test_a_credential_cdr_has_never_heard_of_notifies_the_state_once(self):
        self._put_license(1, 'rd-unknown')
        self._put_license(2, 'rd-unknown-too')

        resp = self._run(1, 2)

        self.assertEqual([], resp['batchItemFailures'])
        self.assertEqual('INVALID', self._status(1))
        self.send_email.assert_called_once()
        self.assertEqual('ID_NOT_FOUND', self.send_email.call_args.kwargs['reason'])
        self.assertEqual(2, len(self.send_email.call_args.kwargs['licenses']))

    def test_the_default_provider_id_constant_is_not_what_these_tests_use(self):
        # guard: these tests build their own provider ids so they never collide with the shared test data
        self.assertNotIn(DEFAULT_PROVIDER_ID, {self._provider_id(n) for n in range(1, 10)})
