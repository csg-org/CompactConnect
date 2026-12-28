import json
from datetime import date
from unittest.mock import MagicMock, patch

import requests
from cc_common.cdr_validation import (
    CdrValidationClient,
    CdrValidationReason,
    CdrValidationStatus,
    evaluate_license,
    normalize_name,
    requires_cdr_lookup,
)

from tests import TstLambdas

ENDPOINT = 'https://cdr.example.com/practitioners'


def _practitioner(id_='rd-1', first='Judy', last='Samsky', birthday='1959-04-30', status='Y'):
    return {
        'ID': id_,
        'FirstName': first,
        'LastName': last,
        'MiddleName': 'P',
        'Birthday': birthday,
        'CredStatus': status,
    }


def _evaluate(practitioners, **overrides):
    kwargs = {
        'rd_cred_id': 'rd-1',
        'alternate_validation_path': None,
        'given_name': 'Judy',
        'family_name': 'Samsky',
        'date_of_birth': date(1959, 4, 30),
        'practitioners': practitioners,
        **overrides,
    }
    return evaluate_license(**kwargs)


class TestNormalizeName(TstLambdas):
    def test_ignores_case_accents_and_spacing(self):
        self.assertEqual('bjorkgudmundsdottir', normalize_name('  BJÖRK   Guðmundsdóttir '))
        self.assertEqual(normalize_name('Björk'), normalize_name('Bjork'))

    def test_ignores_punctuation_and_word_breaks(self):
        for first, second in (
            ("O'Brien", 'OBrien'),
            ('O\u2019Brien', 'O Brien'),
            ('Kaʻawa', "Ka'awa"),
            ('Kaʼawa', 'Kaawa'),
            ('Mary-Jane', 'MaryJane'),
            ('Mary\u2013Jane', 'Mary Jane'),
            ('De La Cruz', 'DeLaCruz'),
            ('St. John', 'St John'),
            ('Smith, Jr.', 'Smith Jr'),
        ):
            self.assertEqual(normalize_name(first), normalize_name(second), f'{first} / {second}')

    def test_different_names_stay_different(self):
        for first, second in (('Garcia-Lopez', 'Garcia'), ('Mary A', 'Mary'), ('Smith Jr', 'Smith')):
            self.assertNotEqual(normalize_name(first), normalize_name(second), f'{first} / {second}')

    def test_letters_without_a_unicode_decomposition_are_transliterated(self):
        self.assertEqual(normalize_name('Gudmundsdottir'), normalize_name('Guðmundsdóttir'))
        self.assertEqual(normalize_name('Soren'), normalize_name('Søren'))
        self.assertEqual(normalize_name('Lukasz'), normalize_name('Łukasz'))
        self.assertEqual(normalize_name('Strasse'), normalize_name('Straße'))

    def test_names_in_other_scripts_are_kept(self):
        for name in ('Αλέξανδρος', 'Анастасия', '田中', 'محمد', 'อรุณ'):
            self.assertNotEqual('', normalize_name(name), name)
        # case and spacing are still ignored
        self.assertEqual(normalize_name('АНАСТАСИЯ'), normalize_name(' анастасия '))
        self.assertNotEqual(normalize_name('Αλέξανδρος'), normalize_name('Анастасия'))
        self.assertEqual(normalize_name('田中 太郎'), normalize_name('田中・太郎'))

    def test_blank_values_are_empty(self):
        self.assertEqual('', normalize_name(None))
        self.assertEqual('', normalize_name('   '))


class TestEvaluateLicense(TstLambdas):
    def test_matching_active_credential_is_valid(self):
        outcome = _evaluate({'rd-1': _practitioner()})
        self.assertEqual(CdrValidationStatus.VALID, outcome.status)
        self.assertIsNone(outcome.reason)
        self.assertEqual((), outcome.mismatched_fields)

    def test_match_tolerates_case_accents_and_birthday_time_component(self):
        outcome = _evaluate(
            {'rd-1': _practitioner(first='JÜDY', last=' samsky ', birthday='1959-04-30T00:00:00')},
            given_name='Judy',
        )
        self.assertEqual(CdrValidationStatus.VALID, outcome.status)

    def test_alternate_validation_path_is_valid_without_consulting_cdr(self):
        outcome = _evaluate({}, alternate_validation_path=True, rd_cred_id=None)
        self.assertEqual(CdrValidationStatus.VALID, outcome.status)
        # even when CDR would have said the credential is bad
        outcome = _evaluate({'rd-1': _practitioner(status='N')}, alternate_validation_path=True)
        self.assertEqual(CdrValidationStatus.VALID, outcome.status)

    def test_alternate_validation_path_false_is_the_same_as_unset(self):
        outcome = _evaluate({}, alternate_validation_path=False, rd_cred_id=None)
        self.assertEqual(CdrValidationReason.ID_NOT_UPLOADED, outcome.reason)

    def test_missing_id_is_reason_1_not_uploaded(self):
        for missing in (None, ''):
            outcome = _evaluate({}, rd_cred_id=missing)
            self.assertEqual(CdrValidationStatus.INVALID, outcome.status)
            self.assertEqual(CdrValidationReason.ID_NOT_UPLOADED, outcome.reason)

    def test_blank_response_entry_is_reason_2_not_found(self):
        blank = _practitioner(id_='rd-1', first='', last='', birthday='', status='N')
        blank['MiddleName'] = ''
        outcome = _evaluate({'rd-1': blank})
        self.assertEqual(CdrValidationReason.ID_NOT_FOUND, outcome.reason)
        self.assertEqual((), outcome.mismatched_fields)

    def test_id_absent_from_response_is_reason_2_not_found(self):
        outcome = _evaluate({'someone-else': _practitioner(id_='someone-else')})
        self.assertEqual(CdrValidationReason.ID_NOT_FOUND, outcome.reason)

    def test_inactive_credential_with_matching_details_is_reason_3(self):
        outcome = _evaluate({'rd-1': _practitioner(status='N')})
        self.assertEqual(CdrValidationStatus.INVALID, outcome.status)
        self.assertEqual(CdrValidationReason.ID_INVALID, outcome.reason)
        self.assertEqual((), outcome.mismatched_fields)

    def test_active_credential_with_mismatched_details_is_reason_4_and_names_the_fields(self):
        outcome = _evaluate({'rd-1': _practitioner(first='Valerie', birthday='1961-06-30')})
        self.assertEqual(CdrValidationReason.DETAILS_MISMATCH, outcome.reason)
        self.assertEqual(('givenName', 'dateOfBirth'), outcome.mismatched_fields)

    def test_inactive_credential_with_mismatched_details_is_reason_5_and_names_the_fields(self):
        outcome = _evaluate({'rd-1': _practitioner(last='Revinski', status='N')})
        self.assertEqual(CdrValidationReason.ID_INVALID_AND_DETAILS_MISMATCH, outcome.reason)
        self.assertEqual(('familyName',), outcome.mismatched_fields)

    def test_each_compared_field_is_checked_on_its_own(self):
        cases = {
            'givenName': _practitioner(first='Other'),
            'familyName': _practitioner(last='Other'),
            'dateOfBirth': _practitioner(birthday='1959-04-29'),
        }
        for field_name, practitioner in cases.items():
            with self.subTest(field_name):
                self.assertEqual((field_name,), _evaluate({'rd-1': practitioner}).mismatched_fields)

    def test_blank_or_unparseable_details_do_not_match(self):
        outcome = _evaluate({'rd-1': _practitioner(first='', birthday='not-a-date')})
        self.assertEqual(('givenName', 'dateOfBirth'), outcome.mismatched_fields)

    def test_missing_cred_status_is_not_active(self):
        practitioner = _practitioner()
        del practitioner['CredStatus']
        self.assertEqual(CdrValidationReason.ID_INVALID, _evaluate({'rd-1': practitioner}).reason)

    def test_requires_cdr_lookup(self):
        self.assertTrue(requires_cdr_lookup(rd_cred_id='rd-1', alternate_validation_path=None))
        self.assertTrue(requires_cdr_lookup(rd_cred_id='rd-1', alternate_validation_path=False))
        self.assertFalse(requires_cdr_lookup(rd_cred_id='rd-1', alternate_validation_path=True))
        self.assertFalse(requires_cdr_lookup(rd_cred_id=None, alternate_validation_path=None))


def _response(status_code=200, body=None, headers=None):
    response = MagicMock(spec=requests.Response)
    response.status_code = status_code
    response.ok = status_code < 400
    response.headers = headers or {}
    response.json.return_value = body if body is not None else {'Practitioners': []}
    return response


class TestCdrValidationClient(TstLambdas):
    def setUp(self):
        from cc_common.config import config

        self.sleep = MagicMock(name='sleep')
        self.client = CdrValidationClient(batch_size=2, sleep=self.sleep)
        # TstLambdas swaps in a fresh config per test class, so patch the one this module actually uses
        for target, value in (
            ('cc_common.cdr_validation.config', config),
            ('cc_common.cdr_validation._get_cdr_token', lambda: 'secret-token'),
        ):
            patcher = patch(target, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        env_patcher = patch.dict('os.environ', {'CDR_VALIDATION_ENDPOINT': ENDPOINT})
        env_patcher.start()
        self.addCleanup(env_patcher.stop)

    def _posted_ids(self, mock_post):
        return [
            call.kwargs['data'] and json.loads(call.kwargs['data'])['ids'].split(',')
            for call in mock_post.call_args_list
        ]

    @patch('cc_common.cdr_validation.requests.post')
    def test_sends_comma_separated_ids_with_bearer_token(self, mock_post):
        mock_post.return_value = _response(body={'Practitioners': [_practitioner('a'), _practitioner('b')]})

        result = self.client.lookup(['b', 'a'])

        mock_post.assert_called_once()
        self.assertEqual(ENDPOINT, mock_post.call_args.args[0])
        self.assertEqual(
            {'Authorization': 'Bearer secret-token', 'Content-Type': 'application/json'},
            mock_post.call_args.kwargs['headers'],
        )
        self.assertEqual({'ids': 'a,b'}, json.loads(mock_post.call_args.kwargs['data']))
        self.assertEqual({'a', 'b'}, set(result.practitioners))
        self.assertEqual(set(), result.failed_ids)

    @patch('cc_common.cdr_validation.requests.post')
    def test_dedupes_ids_and_splits_them_into_batches(self, mock_post):
        mock_post.return_value = _response()

        self.client.lookup(['e', 'a', 'a', 'c', 'b', 'd', 'e'])

        self.assertEqual([['a', 'b'], ['c', 'd'], ['e']], self._posted_ids(mock_post))

    @patch('cc_common.cdr_validation.requests.post')
    def test_no_ids_means_no_request(self, mock_post):
        result = self.client.lookup([])

        mock_post.assert_not_called()
        self.assertEqual({}, result.practitioners)

    @patch('cc_common.cdr_validation.requests.post')
    def test_ignores_practitioners_that_were_not_requested(self, mock_post):
        mock_post.return_value = _response(body={'Practitioners': [_practitioner('a'), _practitioner('zzz')]})

        result = self.client.lookup(['a'])

        self.assertEqual({'a'}, set(result.practitioners))

    @patch('cc_common.cdr_validation.requests.post')
    def test_retries_server_errors_with_backoff_then_succeeds(self, mock_post):
        mock_post.side_effect = [
            _response(503),
            _response(500),
            _response(body={'Practitioners': [_practitioner('a')]}),
        ]

        result = self.client.lookup(['a'])

        self.assertEqual(3, mock_post.call_count)
        self.assertEqual([1, 2], [call.args[0] for call in self.sleep.call_args_list])
        self.assertEqual({'a'}, set(result.practitioners))
        self.assertEqual(set(), result.failed_ids)

    @patch('cc_common.cdr_validation.requests.post')
    def test_rate_limiting_honors_retry_after(self, mock_post):
        mock_post.side_effect = [_response(429, headers={'Retry-After': '7'}), _response()]

        result = self.client.lookup(['a'])

        self.assertEqual([7], [call.args[0] for call in self.sleep.call_args_list])
        self.assertEqual(set(), result.failed_ids)

    @patch('cc_common.cdr_validation.requests.post')
    def test_retry_after_is_capped(self, mock_post):
        mock_post.side_effect = [_response(429, headers={'Retry-After': '3600'}), _response()]

        self.client.lookup(['a'])

        self.assertEqual([30], [call.args[0] for call in self.sleep.call_args_list])

    @patch('cc_common.cdr_validation.requests.post')
    def test_retries_connection_errors_and_timeouts(self, mock_post):
        mock_post.side_effect = [requests.ConnectionError(), requests.Timeout(), _response()]

        result = self.client.lookup(['a'])

        self.assertEqual(3, mock_post.call_count)
        self.assertEqual(set(), result.failed_ids)

    @patch('cc_common.cdr_validation.requests.post')
    def test_reports_ids_as_failed_after_exhausting_retries(self, mock_post):
        mock_post.return_value = _response(503)

        result = self.client.lookup(['a', 'b'])

        self.assertEqual(3, mock_post.call_count)
        self.assertEqual({'a', 'b'}, result.failed_ids)
        self.assertEqual({}, result.practitioners)

    @patch('cc_common.cdr_validation.requests.post')
    def test_does_not_retry_rejected_requests(self, mock_post):
        mock_post.return_value = _response(401)

        result = self.client.lookup(['a'])

        mock_post.assert_called_once()
        self.sleep.assert_not_called()
        self.assertEqual({'a'}, result.failed_ids)

    @patch('cc_common.cdr_validation.requests.post')
    def test_a_failed_batch_does_not_discard_the_others(self, mock_post):
        mock_post.side_effect = [
            _response(body={'Practitioners': [_practitioner('a'), _practitioner('b')]}),
            _response(401),
            _response(body={'Practitioners': [_practitioner('e')]}),
        ]

        result = self.client.lookup(['a', 'b', 'c', 'd', 'e'])

        self.assertEqual({'a', 'b', 'e'}, set(result.practitioners))
        self.assertEqual({'c', 'd'}, result.failed_ids)

    @patch('cc_common.cdr_validation.requests.post')
    def test_malformed_response_fails_only_that_batch(self, mock_post):
        bad = _response()
        bad.json.return_value = {'unexpected': []}
        mock_post.side_effect = [bad, _response(body={'Practitioners': [_practitioner('c')]})]

        result = self.client.lookup(['a', 'b', 'c'])

        self.assertEqual({'a', 'b'}, result.failed_ids)
        self.assertEqual({'c'}, set(result.practitioners))
