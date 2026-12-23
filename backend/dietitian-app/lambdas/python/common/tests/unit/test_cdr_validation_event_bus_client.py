import json
from datetime import UTC, datetime
from unittest.mock import MagicMock, PropertyMock, patch
from uuid import UUID

from marshmallow import ValidationError

from tests import TstLambdas

PROVIDER_ID = UUID('89a6377e-c3a5-40e5-bca5-317ec854c570')


class TestCdrValidationEventBusClient(TstLambdas):
    def setUp(self):
        from cc_common.config import config
        from cc_common.event_bus_client import EventBusClient

        self.mock_events_client = MagicMock(name='events-client')
        config.events_client = self.mock_events_client
        # TstLambdas swaps in a fresh config for every test class, but the event bus client module keeps the
        # config that was current when it was first imported, so point it at the one used here.
        config_patcher = patch('cc_common.event_bus_client.config', config)
        config_patcher.start()
        self.addCleanup(config_patcher.stop)
        self.mock_events_client.put_events.return_value = {'FailedEntryCount': 0}
        # the event time is the current time, so it must not move between calls within a test
        time_patcher = patch(
            'cc_common.config._Config.current_standard_datetime',
            new_callable=PropertyMock,
            return_value=datetime(2024, 11, 8, 23, 59, 59, tzinfo=UTC),
        )
        time_patcher.start()
        self.addCleanup(time_patcher.stop)
        self.client = EventBusClient()

    def _kwargs(self, **overrides):
        from cc_common.data_model.schema.data_event.api import CdrValidationTrigger

        return {
            'source': 'test.source',
            'compact': 'diet',
            'jurisdiction': 'oh',
            'provider_id': PROVIDER_ID,
            'license_type_abbreviation': 'diet',
            'trigger': CdrValidationTrigger.RENEWAL,
            **overrides,
        }

    def test_publish_sends_event_identifying_the_license_and_trigger_only(self):
        self.client.publish_cdr_validation_requested_event(**self._kwargs())

        self.mock_events_client.put_events.assert_called_once()
        (entry,) = self.mock_events_client.put_events.call_args.kwargs['Entries']
        self.assertEqual('test.source', entry['Source'])
        self.assertEqual('license.cdrValidationRequested', entry['DetailType'])
        self.assertEqual(
            {
                'compact': 'diet',
                'jurisdiction': 'oh',
                'providerId': str(PROVIDER_ID),
                'licenseTypeAbbreviation': 'diet',
                'trigger': 'renewal',
                'eventTime': json.loads(entry['Detail'])['eventTime'],
            },
            json.loads(entry['Detail']),
        )

    def test_generate_returns_the_same_entry_the_publish_would_send(self):
        entry = self.client.generate_cdr_validation_requested_event(**self._kwargs())
        self.client.publish_cdr_validation_requested_event(**self._kwargs())

        self.assertEqual(entry, self.mock_events_client.put_events.call_args.kwargs['Entries'][0])
        # generating alone must not publish
        self.assertEqual(1, self.mock_events_client.put_events.call_count)

    def test_a_rejected_entry_is_an_error(self):
        from cc_common.exceptions import CCInternalException

        # PutEvents answers 200 and reports the rejection in the body
        self.mock_events_client.put_events.return_value = {'FailedEntryCount': 1, 'Entries': [{'ErrorCode': 'x'}]}

        with self.assertRaises(CCInternalException):
            self.client.publish_cdr_validation_requested_event(**self._kwargs())

    def test_try_publish_reports_failure_instead_of_raising(self):
        self.assertTrue(self.client.try_publish_cdr_validation_requested_event(**self._kwargs()))

        self.mock_events_client.put_events.side_effect = Exception('event bus unavailable')
        self.assertFalse(self.client.try_publish_cdr_validation_requested_event(**self._kwargs()))

        self.mock_events_client.put_events.side_effect = None
        self.mock_events_client.put_events.return_value = {'FailedEntryCount': 1}
        self.assertFalse(self.client.try_publish_cdr_validation_requested_event(**self._kwargs()))

    def test_every_trigger_is_accepted(self):
        from cc_common.data_model.schema.data_event.api import CdrValidationTrigger

        for trigger in CdrValidationTrigger:
            entry = self.client.generate_cdr_validation_requested_event(**self._kwargs(trigger=trigger))
            self.assertEqual(trigger.value, json.loads(entry['Detail'])['trigger'])

    def test_unknown_trigger_is_rejected(self):
        with self.assertRaises(ValueError):
            self.client.generate_cdr_validation_requested_event(**self._kwargs(trigger='somethingElse'))

    def test_invalid_jurisdiction_is_rejected(self):
        with self.assertRaises(ValidationError):
            self.client.generate_cdr_validation_requested_event(**self._kwargs(jurisdiction='not-a-state'))
