"""License ingest records one invoice charge when an upload makes a licensee billable."""

import json
from datetime import datetime
from unittest.mock import patch

from boto3.dynamodb.conditions import Key
from moto import mock_aws

from .. import TstFunction

PROVIDER_ID = '89a6377e-c3a5-40e5-bca5-317ec854c570'
LMSW = 'licensed master social worker'


@mock_aws
class TestIngestInvoiceCharges(TstFunction):
    def _upload(self, scope, *, on='2026-09-10', **overrides):
        self.assertEqual({'batchItemFailures': []}, self._ingest(scope, on=on, **overrides))

    def _ingest(self, scope, *, on='2026-09-10', **overrides):
        from handlers.ingest import ingest_license_message

        with open('../common/tests/resources/ingest/event-bridge-message.json') as f:
            message = json.load(f)
        message['detail'].update(
            {'licenseScope': scope, 'dateOfExpiration': '2027-06-30', 'dateOfRenewal': '2025-06-30', **overrides}
        )
        event = {'Records': [{'messageId': '123', 'body': json.dumps(message)}]}
        with patch(
            'cc_common.config._Config.current_standard_datetime', datetime.fromisoformat(f'{on}T12:00:00+00:00')
        ):
            return ingest_license_message(event, self.mock_context)

    def _charges(self):
        items = self._provider_table.query(
            KeyConditionExpression=Key('pk').eq(f'socw#PROVIDER#{PROVIDER_ID}')
            & Key('sk').begins_with('socw#PROVIDER#invoice/')
        )['Items']
        return sorted(items, key=lambda item: item['privilegeDate'])

    def test_completing_the_pair_records_the_charge_with_all_dates(self):
        self._upload('single-state', on='2026-08-20', dateOfIssuance='2021-02-03')
        self.assertEqual([], self._charges())

        self._upload('multi-state', on='2026-09-10', dateOfIssuance='2022-04-05')

        [charge] = self._charges()
        expected = {
            'type': 'invoiceCharge',
            'jurisdiction': 'oh',
            'licenseType': 'licensed clinical social worker',
            'category': 'new',
            'trigger': 'multiStateUpload',
            'privilegeDate': '2026-09-10',
            'paidThrough': '2027-06-30',
            'singleStateDateOfIssuance': '2021-02-03',
            'singleStateDateUploaded': '2026-08-20',
            'multiStateDateOfIssuance': '2022-04-05',
            'multiStateDateUploaded': '2026-09-10',
            'invoiceMonthGSIPK': 'C#socw#INVOICE#2026-09',
        }
        self.assertDictPartialMatch(expected, charge)

    def test_single_state_added_to_an_existing_multi_state_is_the_trigger(self):
        self._upload('multi-state', on='2026-08-20')
        self._upload('single-state', on='2026-09-10')

        [charge] = self._charges()
        self.assertEqual(('singleStateUpload', '2026-09-10'), (charge['trigger'], charge['privilegeDate']))

    def test_change_to_eligible_is_billed(self):
        self._upload('single-state', on='2026-08-01', compactEligibility='ineligible')
        self._upload('multi-state', on='2026-08-01', compactEligibility='ineligible')
        self._upload('single-state', on='2026-09-01')
        self._upload('multi-state', on='2026-09-02')

        [charge] = self._charges()
        self.assertEqual(('eligibilityChange', '2026-09-02'), (charge['trigger'], charge['privilegeDate']))

    def test_ineligible_then_eligible_again_within_the_term_is_not_billed_twice(self):
        self._upload('single-state', on='2026-09-01')
        self._upload('multi-state', on='2026-09-01')
        self._upload('multi-state', on='2026-10-01', compactEligibility='ineligible')
        self._upload('multi-state', on='2026-11-01')

        self.assertEqual(1, len(self._charges()))

    def test_second_license_type_in_the_same_state_is_not_billed(self):
        for license_type in ('licensed clinical social worker', LMSW):
            self._upload('single-state', licenseType=license_type)
            self._upload('multi-state', licenseType=license_type)

        self.assertEqual(1, len(self._charges()))

    def test_renewal_records_a_second_charge(self):
        self._upload('single-state', on='2026-09-01')
        self._upload('multi-state', on='2026-09-01')
        self._upload('multi-state', on='2027-05-01', dateOfExpiration='2029-06-30', dateOfRenewal='2027-05-01')

        charges = self._charges()
        self.assertEqual(['new', 'renewal'], [charge['category'] for charge in charges])
        self.assertEqual(('renewal', '2029-06-30'), (charges[1]['trigger'], charges[1]['paidThrough']))

    def test_reupload_of_a_second_type_after_the_paid_term_is_not_billed(self):
        for license_type, expires in (('licensed clinical social worker', '2027-06-30'), (LMSW, '2030-06-30')):
            for scope in ('single-state', 'multi-state'):
                self._upload(scope, licenseType=license_type, dateOfExpiration=expires)

        for scope in ('single-state', 'multi-state'):
            self._upload(scope, on='2027-08-01', licenseType=LMSW, dateOfExpiration='2030-06-30')

        self.assertEqual(1, len(self._charges()))

    def test_upload_that_changes_the_home_state_bills_that_state(self):
        # Nebraska holds a pair that is not home while Ohio's multi-state license is newer
        for jurisdiction, issued in (('oh', '2024-01-01'), ('ne', '2022-01-01')):
            for scope in ('single-state', 'multi-state'):
                self._upload(scope, jurisdiction=jurisdiction, dateOfIssuance=issued, dateOfRenewal=issued)
        self.assertEqual(['oh'], [charge['jurisdiction'] for charge in self._charges()])

        # Ohio corrects its dates to be older, which makes Nebraska home
        self._upload('multi-state', on='2026-10-01', dateOfIssuance='2020-01-01', dateOfRenewal='2020-01-01')

        self.assertEqual({'oh', 'ne'}, {charge['jurisdiction'] for charge in self._charges()})

    def _upload_after_stale_read(self, stale_result, scope, **overrides):
        """Upload a license whose first read of the person's records is out of date."""
        from cc_common.data_model.data_client import DataClient

        read = DataClient.get_provider_user_records
        reads = []

        def stale_then_current(client, **kwargs):
            reads.append(kwargs)
            if len(reads) == 1:
                return stale_result()
            return read(client, **kwargs)

        with patch.object(DataClient, 'get_provider_user_records', stale_then_current):
            self._upload(scope, **overrides)
        return len(reads)

    def _current_records(self):
        return self.config.data_client.get_provider_user_records(compact='socw', provider_id=PROVIDER_ID)

    def test_pair_ingested_at_the_same_moment_is_billed_and_gets_a_cuid(self):
        from cc_common.exceptions import CCNotFoundException

        def not_saved_yet():
            raise CCNotFoundException('not saved yet')

        self._upload('single-state')

        reads = self._upload_after_stale_read(not_saved_yet, 'multi-state')

        self.assertEqual(2, reads)
        self.assertEqual(1, len(self._charges()))
        self.assertIsNotNone(self._current_records().get_provider_record().publicCompactIdentifier)

    def test_two_license_types_qualifying_at_the_same_moment_are_billed_once(self):
        self._upload('single-state')
        self._upload('single-state', licenseType=LMSW)
        # Read before the first license type was completed
        before = self._current_records()
        self._upload('multi-state')

        self._upload_after_stale_read(lambda: before, 'multi-state', licenseType=LMSW)

        self.assertEqual(1, len(self._charges()))

    def test_upload_that_keeps_losing_is_reported_as_failed_and_writes_nothing(self):
        from cc_common.data_model.data_client import DataClient

        self._upload('single-state')
        before = self._current_records()
        self._upload('single-state', licenseType=LMSW)

        with patch.object(DataClient, 'get_provider_user_records', lambda *_args, **_kwargs: before):
            with patch('handlers.ingest.time.sleep'):
                result = self._ingest('multi-state')

        self.assertEqual({'batchItemFailures': [{'itemIdentifier': '123'}]}, result)
        self.assertEqual([], self._charges())

    def test_charge_records_the_state_whose_upload_made_it_due(self):
        self._upload('single-state')
        self._upload('multi-state')

        [charge] = self._charges()
        self.assertEqual('oh', charge['uploadJurisdiction'])
