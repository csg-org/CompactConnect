import json
from datetime import UTC, datetime
from unittest.mock import patch

from marshmallow import ValidationError

from tests import TstLambdas


class TestProviderRecordSchema(TstLambdas):
    def test_serde(self):
        """Test round-trip deserialization/serialization"""
        from cc_common.data_model.schema import PsypactProviderRecordSchema

        with open('tests/resources/dynamo/provider.json') as f:
            expected_provider_record = json.load(f)
        # Convert this to the expected type coming out of the DB
        expected_provider_record['privilegeJurisdictions'] = set(expected_provider_record['privilegeJurisdictions'])

        schema = PsypactProviderRecordSchema()
        loaded_record = schema.load(expected_provider_record.copy())
        # assert licenseStatus field is added
        self.assertIn('licenseStatus', loaded_record)

        license_record = schema.dump(schema.load(expected_provider_record.copy()))
        # assert that the licenseStatus field was stripped from the data on dump
        self.assertNotIn('licenseStatus', license_record)

        # These are dynamic and so won't match
        del expected_provider_record['dateOfUpdate']
        del license_record['dateOfUpdate']
        del expected_provider_record['providerDateOfUpdate']
        del license_record['providerDateOfUpdate']
        del expected_provider_record['jurisdictionUploadedLicenseStatus']
        del expected_provider_record['jurisdictionUploadedCompactEligibility']
        self.assertNotIn('jurisdictionUploadedLicenseStatus', license_record)
        self.assertNotIn('jurisdictionUploadedCompactEligibility', license_record)

        self.assertEqual(expected_provider_record, license_record)

    def test_invalid(self):
        from cc_common.data_model.schema import PsypactProviderRecordSchema

        with open('tests/resources/dynamo/provider.json') as f:
            license_data = json.load(f)
        license_data.pop('providerId')

        with self.assertRaises(ValidationError):
            PsypactProviderRecordSchema().load(license_data)

    def test_provider_record_schema_sets_status_to_inactive_if_license_expired(self):
        """Test round-trip serialization/deserialization of license records"""
        from cc_common.data_model.schema import PsypactProviderRecordSchema

        with open('tests/resources/dynamo/provider.json') as f:
            raw_provider_data = json.load(f)
            raw_provider_data['dateOfExpiration'] = '2020-01-01'

        schema = PsypactProviderRecordSchema()
        provider_data = schema.load(raw_provider_data)

        self.assertEqual('inactive', provider_data['licenseStatus'])

    def test_provider_record_schema_sets_status_to_inactive_if_license_status_inactive(self):
        """Test round-trip serialization/deserialization of license records"""
        from cc_common.data_model.schema import PsypactProviderRecordSchema

        with open('tests/resources/dynamo/provider.json') as f:
            raw_provider_data = json.load(f)
            raw_provider_data['dateOfExpiration'] = '2100-01-01'
            raw_provider_data['jurisdictionUploadedLicenseStatus'] = 'inactive'

        schema = PsypactProviderRecordSchema()
        provider_data = schema.load(raw_provider_data)

        self.assertEqual('inactive', provider_data['licenseStatus'])
        self.assertEqual('ineligible', provider_data['compactEligibility'])

    def test_provider_compact_ineligible_if_current_home_jurisdiction_does_not_match_license_jurisdiction(self):
        """Test case where user has moved to a different jurisdiction than their last known eligible license"""
        from cc_common.data_model.schema import PsypactProviderRecordSchema

        with open('tests/resources/dynamo/provider.json') as f:
            raw_provider_data = json.load(f)
            raw_provider_data['dateOfExpiration'] = '2100-01-01'
            raw_provider_data['licenseJurisdiction'] = 'oh'
            raw_provider_data['currentHomeJurisdiction'] = 'az'

        schema = PsypactProviderRecordSchema()
        provider_data = schema.load(raw_provider_data)

        self.assertEqual('active', provider_data['licenseStatus'])
        self.assertEqual('ineligible', provider_data['compactEligibility'])

    def test_prov_date_of_update_matches_new_date_of_update(self):
        """
        When a provider record is serialized date of update fields should be processed like:
        1) dateOfUpdate is overwritten with the current time
        2) providerDateOfUpdate is overwritten with the new dateOfUpdate
        3) The resulting serialized record has both fields updated to the current time

        If 2 happens before 1, we could have an incorrect value in providerDateOfUpdate, which would
        break time-based querying of providers
        """
        from cc_common.data_model.schema import PsypactProviderRecordSchema

        with open('tests/resources/dynamo/provider.json') as f:
            expected_provider_record = json.load(f)

        old_date_of_update = datetime(2024, 1, 1, 0, 0, 0, tzinfo=UTC)
        new_date_of_update = datetime(2025, 2, 1, 0, 0, 0, tzinfo=UTC)
        expected_provider_record['dateOfUpdate'] = old_date_of_update.isoformat()

        # The schema stamps dateOfUpdate from the config object it imported, which
        # setUpClass does not replace.
        from common_lambdas.data_model.schema import base_record

        schema = PsypactProviderRecordSchema()

        with patch.object(type(base_record.config), 'current_standard_datetime', new_date_of_update):
            loaded_record = schema.load(expected_provider_record.copy())
            # Verify we have the expected _old_ dateOfUpdate on load
            self.assertEqual(loaded_record['dateOfUpdate'], old_date_of_update)

            dumped_record = schema.dump(schema.load(expected_provider_record.copy()))

            self.assertEqual(new_date_of_update.isoformat(), dumped_record['dateOfUpdate'])
            # If 1 and 2 happened out of order, `providerDateOfUpdate` will be incorrect
            self.assertEqual(new_date_of_update.isoformat(), dumped_record['providerDateOfUpdate'])

    def test_registered_provider_loads_without_a_license(self):
        from cc_common.data_model.schema import PsypactProviderRecordSchema

        loaded = PsypactProviderRecordSchema().load(
            {
                'pk': 'psypact#PROVIDER#89a6377e-c3a5-40e5-bca5-317ec854c570',
                'sk': 'psypact#PROVIDER',
                'type': 'provider',
                'providerId': '89a6377e-c3a5-40e5-bca5-317ec854c570',
                'compact': 'psypact',
                'givenName': 'Ada',
                'familyName': 'Lovelace',
                'compactConnectRegisteredEmailAddress': 'ada@example.com',
                'dateOfUpdate': '2026-01-01T00:00:00+00:00',
            }
        )

        self.assertEqual('Ada', loaded['givenName'])
        self.assertNotIn('jurisdictionUploadedLicenseStatus', loaded)
        self.assertNotIn('dateOfExpiration', loaded)
        self.assertNotIn('licenseStatus', loaded)

    def test_query_load_uses_psypact_schema_after_the_jcc_module_registers(self):
        from cc_common.data_model.schema.provider.record import PsypactProviderRecordSchema
        from cc_common.utils import load_records_into_schemas
        from common_lambdas.data_model.schema.base_record import BaseRecordSchema
        from marshmallow import pre_load

        class StolenProviderSchema(BaseRecordSchema):
            """Stand-in for the shared provider schema that indexes the uploaded status."""

            @pre_load
            def _require_uploaded_status(self, in_data, **kwargs):  # noqa: ARG002
                in_data['jurisdictionUploadedLicenseStatus']
                return in_data

        BaseRecordSchema.register_schema('provider')(StolenProviderSchema)
        self.addCleanup(lambda: BaseRecordSchema.register_schema('provider')(PsypactProviderRecordSchema))
        self.assertIsInstance(BaseRecordSchema.get_schema_by_type('provider'), StolenProviderSchema)
        loaded = load_records_into_schemas(
            [
                {
                    'pk': 'psypact#PROVIDER#89a6377e-c3a5-40e5-bca5-317ec854c570',
                    'sk': 'psypact#PROVIDER',
                    'type': 'provider',
                    'providerId': '89a6377e-c3a5-40e5-bca5-317ec854c570',
                    'compact': 'psypact',
                    'givenName': 'Ada',
                    'familyName': 'Lovelace',
                    'compactConnectRegisteredEmailAddress': 'ada@example.com',
                    'dateOfUpdate': '2026-01-01T00:00:00+00:00',
                }
            ]
        )

        self.assertEqual('Ada', loaded[0]['givenName'])
        self.assertNotIn('jurisdictionUploadedLicenseStatus', loaded[0])

    def test_shared_provider_classes_load_a_provider_without_uploaded_status(self):
        from cc_common.data_model.schema.provider.record import register_psypact_provider_schema
        from common_lambdas.data_model.schema.common import UpdateCategory
        from common_lambdas.data_model.schema.provider import ProviderData as SharedProviderData
        from common_lambdas.data_model.schema.provider.jcc_provider import ProviderData as JccProviderData
        from common_lambdas.data_model.schema.provider.jcc_provider import ProviderUpdateData as JccProviderUpdateData

        original_schemas = (
            SharedProviderData._record_schema,  # noqa: SLF001 class attribute is the load schema
            JccProviderData._record_schema,  # noqa: SLF001 class attribute is the load schema
            JccProviderUpdateData._record_schema,  # noqa: SLF001 class attribute is the load schema
        )

        def restore_schemas():
            SharedProviderData._record_schema = original_schemas[0]  # noqa: SLF001 class attribute is the load schema
            JccProviderData._record_schema = original_schemas[1]  # noqa: SLF001 class attribute is the load schema
            JccProviderUpdateData._record_schema = original_schemas[2]  # noqa: SLF001 class attribute is the load schema

        self.addCleanup(restore_schemas)
        register_psypact_provider_schema()

        provider = SharedProviderData.from_database_record(
            {
                'pk': 'psypact#PROVIDER#89a6377e-c3a5-40e5-bca5-317ec854c570',
                'sk': 'psypact#PROVIDER',
                'type': 'provider',
                'providerId': '89a6377e-c3a5-40e5-bca5-317ec854c570',
                'compact': 'psypact',
                'givenName': 'Ada',
                'familyName': 'Lovelace',
                'dateOfExpiration': '2026-12-31',
                'dateOfUpdate': '2026-01-01T00:00:00+00:00',
            }
        )

        self.assertEqual('Ada', provider.givenName)
        self.assertNotIn('jurisdictionUploadedLicenseStatus', provider.to_dict())

        update = JccProviderUpdateData.create_new(
            {
                'updateType': UpdateCategory.MILITARY_AFFILIATION_ENDED,
                'providerId': '89a6377e-c3a5-40e5-bca5-317ec854c570',
                'compact': 'psypact',
                'previous': provider.to_dict(),
                'createDate': datetime(2026, 1, 2, tzinfo=UTC),
                'updatedValues': {},
            }
        )

        self.assertEqual(UpdateCategory.MILITARY_AFFILIATION_ENDED, update.updateType)
        self.assertNotIn('jurisdictionUploadedLicenseStatus', update.previous)
