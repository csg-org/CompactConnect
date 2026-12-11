import json
import os
from unittest import TestCase

from tests import TEST_JURISDICTIONS

os.environ.setdefault('COMPACTS', '["aslp", "octp", "coun", "psypact"]')
os.environ['JURISDICTIONS'] = json.dumps(TEST_JURISDICTIONS)

from cc_common.applicants.application_attestations import (  # noqa: E402
    SECTION_ATTESTATION_IDS,
    apply_attestation_answers,
    freeze_attestations,
    public_attestations,
)
from cc_common.applicants.schema.api import PatchApplicationRequestSchema, assemble_application_response
from common_lambdas.exceptions import CCInternalException, CCInvalidRequestException
from marshmallow import ValidationError


def _latest(version: str, text: str) -> dict:
    return {'version': version, 'text': text}


class TestFreezeApplicationAttestations(TestCase):
    def test_freeze_uses_the_latest_text_and_starts_unanswered(self):
        latest = {
            attestation_id: _latest('1', f'text {attestation_id}')
            for attestation_ids in SECTION_ATTESTATION_IDS.values()
            for attestation_id in attestation_ids
        }
        latest['education-institutional-verification'] = _latest('2', 'newer education text')

        frozen = freeze_attestations(latest)

        education = public_attestations(frozen, 'education')
        self.assertEqual(
            [
                {
                    'attestationId': 'education-institutional-verification',
                    'text': 'newer education text',
                    'version': 2,
                    'value': None,
                }
            ],
            education,
        )
        home_state = [row['attestationId'] for row in public_attestations(frozen, 'homeState')]
        self.assertEqual(['comply-with-state-requirements'], home_state)
        self.assertEqual(
            ['submission-does-not-guarantee-approval'],
            [row['attestationId'] for row in public_attestations(frozen, 'payment')],
        )
        self.assertEqual(21, len(public_attestations(frozen, 'conductHistory')))
        self.assertEqual(9, len(public_attestations(frozen, 'acknowledgements')))

    def test_freeze_fails_when_a_mapped_attestation_is_missing(self):
        with self.assertRaises(CCInternalException):
            freeze_attestations({})

    def test_answers_change_value_only(self):
        frozen = freeze_attestations(
            {
                attestation_id: _latest('1', f'text {attestation_id}')
                for attestation_ids in SECTION_ATTESTATION_IDS.values()
                for attestation_id in attestation_ids
            }
        )
        updated = apply_attestation_answers(
            frozen,
            'payment',
            [
                {
                    'attestationId': 'submission-does-not-guarantee-approval',
                    'text': 'ignored',
                    'version': 4,
                    'value': False,
                }
            ],
        )
        payment = public_attestations(updated, 'payment')[0]
        self.assertEqual('text submission-does-not-guarantee-approval', payment['text'])
        self.assertEqual(1, payment['version'])
        self.assertIs(False, payment['value'])
        self.assertIsNone(public_attestations(updated, 'education')[0]['value'])

        with self.assertRaises(CCInvalidRequestException):
            apply_attestation_answers(
                frozen,
                'education',
                [{'attestationId': 'submission-does-not-guarantee-approval', 'value': True}],
            )

    def test_response_places_answers_on_their_sections(self):
        frozen = freeze_attestations(
            {
                attestation_id: _latest('1', f'text {attestation_id}')
                for attestation_ids in SECTION_ATTESTATION_IDS.values()
                for attestation_id in attestation_ids
            }
        )
        response = assemble_application_response(
            {'applicationId': 'app-1', 'status': 'started', 'compact': 'psypact'},
            [{'sectionName': 'education', 'data': {'institution': 'State'}, 'reviews': []}],
            attestations=frozen,
        )
        self.assertEqual('State', response['education']['institution'])
        self.assertEqual('text education-institutional-verification', response['education']['attestations'][0]['text'])
        self.assertIsNone(response['education']['attestations'][0]['value'])
        self.assertEqual(1, response['payment']['attestations'][0]['version'])
        self.assertNotIn('attestations', response['personalInformation'])
        self.assertNotIn('attestations', response)

    def test_patch_accepts_an_attestation_answer_object(self):
        loaded = PatchApplicationRequestSchema().load(
            {
                'conductHistory': {
                    'attestations': [
                        {
                            'attestationId': 'registered-sex-offender',
                            'text': 'kept by the server',
                            'version': 1,
                            'value': None,
                        }
                    ]
                }
            }
        )
        self.assertIsNone(loaded['conductHistory']['attestations'][0]['value'])
        with self.assertRaises(ValidationError):
            PatchApplicationRequestSchema().load({'acknowledgements': {'attestations': ['signed']}})
