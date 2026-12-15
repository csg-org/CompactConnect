import json
from datetime import UTC, datetime
from unittest.mock import patch
from uuid import UUID, uuid4

from marshmallow import ValidationError

from tests import TstLambdas


class TestLicensePostSchema(TstLambdas):
    def test_validate_post(self):
        from cc_common.data_model.schema.license.api import LicensePostRequestSchema

        with open('tests/resources/api/license-post.json') as f:
            LicensePostRequestSchema().load({'compact': 'socw', 'jurisdiction': 'oh', **json.load(f)})

    def test_validate_post_without_ssn(self):
        """
        A state may omit the SSN, because the license number it always supplies is enough to identify the
        practitioner from a license record already stored for them.
        """
        from cc_common.data_model.schema.license.api import LicensePostRequestSchema

        with open('tests/resources/api/license-post.json') as f:
            license_data = json.load(f)
        license_data.pop('ssn')

        result = LicensePostRequestSchema().load({'compact': 'socw', 'jurisdiction': 'oh', **license_data})

        self.assertNotIn('ssn', result)
        self.assertEqual(license_data['licenseNumber'], result['licenseNumber'])

    def test_invalid_post_without_license_number(self):
        """licenseNumber is required on this endpoint, with or without an ssn."""
        from cc_common.data_model.schema.license.api import LicensePostRequestSchema

        with open('tests/resources/api/license-post.json') as f:
            license_data = json.load(f)
        license_data.pop('licenseNumber')

        with self.assertRaises(ValidationError) as context:
            LicensePostRequestSchema().load({'compact': 'socw', 'jurisdiction': 'oh', **license_data})

        self.assertEqual({'licenseNumber': ['Missing data for required field.']}, context.exception.messages)

    def test_compact_eligible_with_inactive_license_not_allowed(self):
        from cc_common.data_model.schema.license.api import LicensePostRequestSchema

        with open('tests/resources/api/license-post.json') as f:
            license_data = json.load(f)
        license_data['licenseStatus'] = 'inactive'
        license_data['compactEligibility'] = 'eligible'

        with self.assertRaises(ValidationError):
            LicensePostRequestSchema().load({'compact': 'socw', 'jurisdiction': 'oh', **license_data})

    def test_license_scope_single_state_valid(self):
        from cc_common.data_model.schema.license.api import LicensePostRequestSchema

        with open('tests/resources/api/license-post.json') as f:
            license_data = json.load(f)
        license_data['licenseScope'] = 'single-state'

        result = LicensePostRequestSchema().load({'compact': 'socw', 'jurisdiction': 'oh', **license_data})
        self.assertEqual('single-state', result['licenseScope'])

    def test_license_scope_multi_state_valid(self):
        from cc_common.data_model.schema.license.api import LicensePostRequestSchema

        with open('tests/resources/api/license-post.json') as f:
            license_data = json.load(f)
        license_data['licenseScope'] = 'multi-state'

        result = LicensePostRequestSchema().load({'compact': 'socw', 'jurisdiction': 'oh', **license_data})
        self.assertEqual('multi-state', result['licenseScope'])

    def test_license_scope_invalid_value_rejected(self):
        from cc_common.data_model.schema.license.api import LicensePostRequestSchema

        with open('tests/resources/api/license-post.json') as f:
            license_data = json.load(f)
        license_data['licenseScope'] = 'multi-state-invalid'

        with self.assertRaises(ValidationError) as ctx:
            LicensePostRequestSchema().load({'compact': 'socw', 'jurisdiction': 'oh', **license_data})
        self.assertIn('licenseScope', ctx.exception.messages)

    def test_license_scope_missing_raises_validation_error(self):
        from cc_common.data_model.schema.license.api import LicensePostRequestSchema

        with open('tests/resources/api/license-post.json') as f:
            license_data = json.load(f)
        license_data.pop('licenseScope')

        with self.assertRaises(ValidationError) as ctx:
            LicensePostRequestSchema().load({'compact': 'socw', 'jurisdiction': 'oh', **license_data})
        self.assertIn('licenseScope', ctx.exception.messages)

    def test_validate_post_with_previous_ssn(self):
        """previousSSN is an optional field used to trigger an SSN-correction migration."""
        from cc_common.data_model.schema.license.api import LicensePostRequestSchema

        with open('tests/resources/api/license-post.json') as f:
            license_data = json.load(f)
        license_data['previousSSN'] = '123-12-9876'

        result = LicensePostRequestSchema().load({'compact': 'socw', 'jurisdiction': 'oh', **license_data})

        self.assertEqual('123-12-9876', result['previousSSN'])

    def test_validate_post_without_previous_ssn(self):
        """previousSSN must be optional - a standard upload omits it."""
        from cc_common.data_model.schema.license.api import LicensePostRequestSchema

        with open('tests/resources/api/license-post.json') as f:
            license_data = json.load(f)

        result = LicensePostRequestSchema().load({'compact': 'socw', 'jurisdiction': 'oh', **license_data})

        self.assertNotIn('previousSSN', result)

    def test_invalid_previous_ssn_rejected(self):
        from cc_common.data_model.schema.license.api import LicensePostRequestSchema

        with open('tests/resources/api/license-post.json') as f:
            license_data = json.load(f)
        license_data['previousSSN'] = '123129876'

        with self.assertRaises(ValidationError):
            LicensePostRequestSchema().load({'compact': 'socw', 'jurisdiction': 'oh', **license_data})

    def test_previous_ssn_without_ssn_rejected(self):
        """
        previousSSN corrects a wrong SSN, so it is only meaningful alongside the corrected ssn. This
        compact allows SSN-less uploads identified by license number, so an upload carrying previousSSN
        with no ssn is a real possibility, and it would silently do nothing.
        """
        from cc_common.data_model.schema.license.api import LicensePostRequestSchema

        with open('tests/resources/api/license-post.json') as f:
            license_data = json.load(f)
        license_data.pop('ssn')
        license_data['previousSSN'] = '123-12-9876'

        with self.assertRaises(ValidationError) as context:
            LicensePostRequestSchema().load({'compact': 'socw', 'jurisdiction': 'oh', **license_data})

        self.assertEqual(
            {'previousSSN': ['previousSSN may only be provided together with ssn.']},
            context.exception.messages,
        )

    def test_license_type_not_recognized_in_jurisdiction_raises_validation_error(self):
        from cc_common.data_model.schema.license.api import LicensePostRequestSchema

        with open('tests/resources/api/license-post.json') as f:
            license_data = json.load(f)
        license_data['licenseType'] = 'licensed bachelors social worker'

        with self.assertRaises(ValidationError) as ctx:
            LicensePostRequestSchema().load({'compact': 'socw', 'jurisdiction': 'co', **license_data})
        self.assertEqual(
            {'licenseType': ['License type licensed bachelors social worker is not recognized in jurisdiction co.']},
            ctx.exception.messages,
        )

    def test_license_type_recognized_in_jurisdiction_passes_validation(self):
        from cc_common.data_model.schema.license.api import LicensePostRequestSchema

        with open('tests/resources/api/license-post.json') as f:
            license_data = json.load(f)
        license_data['licenseType'] = 'licensed bachelors social worker'

        LicensePostRequestSchema().load({'compact': 'socw', 'jurisdiction': 'oh', **license_data})

    def test_optional_upload_fields_are_accepted_and_normalized(self):
        from cc_common.data_model.schema.license.api import LicensePostRequestSchema

        with open('tests/resources/api/license-post.json') as f:
            license_data = json.load(f)
        license_data['country'] = ' United States '
        license_data['altFamilyName'] = ' García '
        license_data['militaryStatus'] = 'false'

        result = LicensePostRequestSchema().load({'compact': 'socw', 'jurisdiction': 'oh', **license_data})

        self.assertEqual('United States', result['country'])
        self.assertEqual('García', result['altFamilyName'])
        self.assertIs(False, result['militaryStatus'])

    def test_optional_upload_fields_may_be_omitted(self):
        from cc_common.data_model.schema.license.api import LicensePostRequestSchema

        with open('tests/resources/api/license-post.json') as f:
            license_data = json.load(f)

        result = LicensePostRequestSchema().load({'compact': 'socw', 'jurisdiction': 'oh', **license_data})

        self.assertNotIn('country', result)
        self.assertNotIn('altFamilyName', result)
        self.assertNotIn('militaryStatus', result)

    def test_optional_upload_fields_reject_null(self):
        from cc_common.data_model.schema.license.api import LicensePostRequestSchema

        for field_name in ('country', 'altFamilyName', 'militaryStatus'):
            with open('tests/resources/api/license-post.json') as f:
                license_data = json.load(f)
            license_data[field_name] = None

            with self.assertRaises(ValidationError) as context:
                LicensePostRequestSchema().load({'compact': 'socw', 'jurisdiction': 'oh', **license_data})

            self.assertIn(field_name, context.exception.messages)


class TestLicenseRecordSchema(TstLambdas):
    def test_serde(self):
        """Test round-trip serialization/deserialization of license records"""
        from cc_common.data_model.schema import LicenseRecordSchema

        with open('tests/resources/dynamo/license.json') as f:
            expected_license = json.load(f)

        schema = LicenseRecordSchema()

        loaded_license = schema.load(expected_license.copy())
        # assert calculated status fields are added
        self.assertIn('licenseStatus', loaded_license)
        self.assertIn('compactEligibility', loaded_license)

        license_data = schema.dump(loaded_license)
        # assert that the calculated status fields were stripped from the data on dump
        self.assertNotIn('licenseStatus', license_data)
        self.assertNotIn('compactEligibility', license_data)

        # Drop dynamic fields that won't match
        del expected_license['dateOfUpdate']
        del license_data['dateOfUpdate']

        self.assertEqual(expected_license, license_data)

    def test_invalid(self):
        from cc_common.data_model.schema import LicenseRecordSchema

        with open('tests/resources/dynamo/license.json') as f:
            license_data = json.load(f)
        license_data.pop('ssnLastFour')

        with self.assertRaises(ValidationError):
            LicenseRecordSchema().load(license_data)

    def test_serialize_from_ingest(self):
        """Licenses are the only record that directly originate from external clients. We'll test their serialization
        as it comes from clients.
        """
        from cc_common.data_model.schema import LicenseRecordSchema
        from cc_common.data_model.schema.license.ingest import LicenseIngestSchema

        with open('tests/resources/dynamo/license.json') as f:
            expected_license_record = json.load(f)

        with open('tests/resources/api/license-post.json') as f:
            license_record = json.load(f)

        # the preprocessor lambda removes the full SSN and replaces it with the last 4 digits as well as the
        # associated provider id within the system.
        license_record['ssnLastFour'] = license_record['ssn'][-4:]
        license_record['providerId'] = expected_license_record['providerId']
        del license_record['ssn']
        license_data = LicenseIngestSchema().load({'compact': 'socw', 'jurisdiction': 'oh', **license_record})

        # Provider will normally be looked up / generated internally, not come from the client
        provider_id = expected_license_record['providerId']

        license_record = LicenseRecordSchema().dump(
            {
                'compact': 'socw',
                'jurisdiction': 'co',
                'providerId': UUID(provider_id),
                'ssnLastFour': '1234',
                **license_data,
            },
        )

        # These are dynamic and so won't match
        del expected_license_record['dateOfUpdate']
        del license_record['dateOfUpdate']

        self.assertEqual(expected_license_record, license_record)

    def test_sets_status_to_inactive_if_license_expired(self):
        from cc_common.data_model.schema import LicenseRecordSchema

        with open('tests/resources/dynamo/license.json') as f:
            raw_license_data = json.load(f)
            raw_license_data['dateOfExpiration'] = '2020-01-01'

        schema = LicenseRecordSchema()
        license_data = schema.load(raw_license_data)

        self.assertEqual('inactive', license_data['licenseStatus'])
        self.assertEqual('ineligible', license_data['compactEligibility'])

    @patch('cc_common.config._Config.current_standard_datetime', datetime.fromisoformat('2024-11-09T03:59:59+00:00'))
    def test_status_is_set_to_active_right_before_expiration_for_utc_minus_four_timezone(self):
        from cc_common.data_model.schema.license.record import LicenseRecordSchema

        with open('tests/resources/dynamo/license.json') as f:
            privilege_data = json.load(f)
            privilege_data['dateOfExpiration'] = '2024-11-08'

        result = LicenseRecordSchema().load(privilege_data)

        self.assertEqual(result['licenseStatus'], 'active')

    @patch('cc_common.config._Config.current_standard_datetime', datetime.fromisoformat('2024-11-09T04:00:00+00:00'))
    def test_status_is_set_to_inactive_right_at_expiration_for_utc_minus_four_timezone(self):
        from cc_common.data_model.schema.license.record import LicenseRecordSchema

        with open('tests/resources/dynamo/license.json') as f:
            privilege_data = json.load(f)
            privilege_data['dateOfExpiration'] = '2024-11-08'

        result = LicenseRecordSchema().load(privilege_data)

        self.assertEqual(result['licenseStatus'], 'inactive')

    def test_license_record_schema_sets_status_to_inactive_if_jurisdiction_status_inactive(self):
        from cc_common.data_model.schema import LicenseRecordSchema

        with open('tests/resources/dynamo/license.json') as f:
            raw_license_data = json.load(f)
            raw_license_data['dateOfExpiration'] = '2100-01-01'
            raw_license_data['jurisdictionUploadedLicenseStatus'] = 'inactive'

        schema = LicenseRecordSchema()
        license_data = schema.load(raw_license_data)

        self.assertEqual('inactive', license_data['licenseStatus'])
        self.assertEqual('ineligible', license_data['compactEligibility'])

    def test_optional_upload_fields_round_trip(self):
        from cc_common.data_model.schema import LicenseRecordSchema

        with open('tests/resources/dynamo/license.json') as f:
            license_data = json.load(f)
        license_data['country'] = 'United States'
        license_data['altFamilyName'] = 'García'
        license_data['militaryStatus'] = False

        schema = LicenseRecordSchema()
        loaded_license = schema.load(license_data)
        dumped_license = schema.dump(loaded_license)

        self.assertEqual('United States', loaded_license['country'])
        self.assertEqual('García', loaded_license['altFamilyName'])
        self.assertIs(False, loaded_license['militaryStatus'])
        self.assertEqual('United States', dumped_license['country'])
        self.assertEqual('García', dumped_license['altFamilyName'])
        self.assertIs(False, dumped_license['militaryStatus'])


class TestLicenseUpdateRecordSchema(TstLambdas):
    @patch('cc_common.config.datetime', autospec=True)
    def test_load_dump(self, mock_datetime):
        from cc_common.data_model.schema.license.record import LicenseUpdateRecordSchema

        # We want to inspect how time-based fields are serialized in this schema, so we'll have to mock datetime.now
        # for predictable results
        mock_datetime.now.return_value = datetime(2020, 4, 7, 12, 59, 59, tzinfo=UTC)

        schema = LicenseUpdateRecordSchema()

        with open('tests/resources/dynamo/license-update.json') as f:
            record = json.load(f)

        loaded_record = schema.load(record)

        dumped_record = schema.dump(loaded_record)

        # Round-trip SERDE with a fixed timestamp demonstrates that our sk generation is deterministic for the same
        # input values, which is an important property for this schema.
        self.assertEqual(record, dumped_record)

    def test_hash_is_deterministic(self):
        """
        Verify that our change hash is consistent for the same previous/updatedValues
        """
        from cc_common.data_model.schema.license.record import LicenseUpdateRecordSchema

        schema = LicenseUpdateRecordSchema()

        with open('tests/resources/dynamo/license-update.json') as f:
            record = json.load(f)

        loaded_record = schema.load(record)
        change_hash = schema.hash_changes(schema.dump(loaded_record))

        alternate_record = schema.dump(
            {
                'type': 'licenseUpdate',
                'providerId': uuid4(),
                'compact': 'socw',
                'jurisdiction': 'ky',
                'licenseType': 'licensed clinical social worker',
                'licenseScope': loaded_record['licenseScope'],
                'updateType': loaded_record['updateType'],
                'createDate': loaded_record['createDate'],
                'effectiveDate': loaded_record['effectiveDate'],
                # These two fields should determine the change hash:
                'previous': loaded_record['previous'].copy(),
                'updatedValues': loaded_record['updatedValues'].copy(),
            }
        )
        self.assertEqual(change_hash, schema.hash_changes(alternate_record))

    def test_hash_is_unique(self):
        """
        Verify that our change hash is unique for the different previous/updatedValues
        """
        from cc_common.data_model.schema.license.record import LicenseUpdateRecordSchema

        schema = LicenseUpdateRecordSchema()

        with open('tests/resources/dynamo/license-update.json') as f:
            record = json.load(f)

        loaded_record = schema.load(record)
        change_hash = schema.hash_changes(schema.dump(loaded_record))

        alternate_record = {
            'type': 'licenseUpdate',
            'providerId': uuid4(),
            'compact': 'socw',
            'jurisdiction': 'ky',
            'licenseType': 'licensed clinical social worker',
            'licenseScope': loaded_record['licenseScope'],
            'updateType': loaded_record['updateType'],
            'createDate': loaded_record['createDate'],
            'effectiveDate': loaded_record['effectiveDate'],
            # These two fields should determine the change hash:
            'previous': loaded_record['previous'].copy(),
            'updatedValues': loaded_record['updatedValues'].copy(),
        }
        # Change one value in the previous values
        alternate_record['previous']['dateOfUpdate'] = datetime(2020, 6, 7, 12, 59, 59, tzinfo=UTC)

        # The hashes should now be different
        self.assertNotEqual(change_hash, schema.hash_changes(schema.dump(alternate_record)))

    def test_invalid_if_missing_investigation_details_when_update_type_is_investigation(self):
        from cc_common.data_model.schema.license.record import LicenseUpdateRecordSchema

        with open('tests/resources/dynamo/license-update.json') as f:
            privilege_data = json.load(f)
        # Privilege investigation updates require an 'investigationDetails' fields
        privilege_data['updateType'] = 'investigation'

        with self.assertRaises(ValidationError) as context:
            LicenseUpdateRecordSchema().load(privilege_data)

        self.assertEqual(
            {'investigationDetails': ['This field is required when update was investigation type']},
            context.exception.messages,
        )

    def test_optional_upload_fields_are_kept_on_change_and_removal(self):
        from cc_common.data_model.schema.license.record import LicenseUpdateRecordSchema

        with open('tests/resources/dynamo/license-update.json') as f:
            record = json.load(f)
        record['previous']['country'] = 'Canada'
        record['previous']['altFamilyName'] = 'García'
        record['previous']['militaryStatus'] = False
        record['updatedValues']['country'] = 'United States'
        record['updatedValues']['militaryStatus'] = True
        record['removedValues'] = ['altFamilyName']

        schema = LicenseUpdateRecordSchema()
        dumped_record = schema.dump(schema.load(record))
        reloaded_record = schema.load(dumped_record)

        self.assertEqual('Canada', reloaded_record['previous']['country'])
        self.assertEqual('García', reloaded_record['previous']['altFamilyName'])
        self.assertIs(False, reloaded_record['previous']['militaryStatus'])
        self.assertEqual('United States', reloaded_record['updatedValues']['country'])
        self.assertIs(True, reloaded_record['updatedValues']['militaryStatus'])
        self.assertNotIn('altFamilyName', reloaded_record['updatedValues'])
        self.assertEqual(['altFamilyName'], reloaded_record['removedValues'])


class TestLicenseIngestSchema(TstLambdas):
    def test_calculated_status_to_jurisdiction_uploaded_status(self):
        from cc_common.data_model.schema.license.ingest import LicenseIngestSchema

        with open('tests/resources/api/license-post.json') as f:
            # This license record contains a `licenseStatus` and `compactEligibility` field
            license_record = json.load(f)

            # the preprocessor lambda removes the full SSN and replaces it with the last 4 digits as well as the
            # associated provider id within the system.
            license_record['ssnLastFour'] = license_record['ssn'][-4:]
            license_record['providerId'] = uuid4()
            del license_record['ssn']

            result = LicenseIngestSchema().load({'compact': 'socw', 'jurisdiction': 'oh', **license_record})
            # Verify that the `licenseStatus` and `compactEligibility` fields are renamed to `jurisdictionUploaded*`
            self.assertEqual('active', result['jurisdictionUploadedLicenseStatus'])
            self.assertEqual('eligible', result['jurisdictionUploadedCompactEligibility'])

    def test_compact_eligible_with_inactive_license_not_allowed(self):
        from cc_common.data_model.schema.license.ingest import LicenseIngestSchema

        with open('tests/resources/api/license-post.json') as f:
            license_record = json.load(f)

        # the preprocessor lambda removes the full SSN and replaces it with the last 4 digits as well as the
        # associated provider id within the system.
        license_record['ssnLastFour'] = license_record['ssn'][-4:]
        license_record['providerId'] = uuid4()
        del license_record['ssn']

        license_record['licenseStatus'] = 'inactive'
        license_record['compactEligibility'] = 'eligible'

        with self.assertRaises(ValidationError):
            LicenseIngestSchema().load({'compact': 'socw', 'jurisdiction': 'oh', **license_record})

    def test_previous_provider_id_loaded(self):
        """
        The preprocessor sets previousProviderId when a previousSSN resolved to a different provider. It
        routes the SSN-correction migration in the ingest handler and is never persisted.
        """
        from cc_common.data_model.schema.license.ingest import LicenseIngestSchema

        with open('tests/resources/api/license-post.json') as f:
            license_record = json.load(f)

        license_record['ssnLastFour'] = license_record['ssn'][-4:]
        license_record['providerId'] = uuid4()
        del license_record['ssn']
        previous_provider_id = uuid4()
        license_record['previousProviderId'] = previous_provider_id

        result = LicenseIngestSchema().load({'compact': 'socw', 'jurisdiction': 'oh', **license_record})

        self.assertEqual(previous_provider_id, result['previousProviderId'])

    def test_previous_provider_id_optional(self):
        """An ordinary upload carries no previousProviderId."""
        from cc_common.data_model.schema.license.ingest import LicenseIngestSchema

        with open('tests/resources/api/license-post.json') as f:
            license_record = json.load(f)

        license_record['ssnLastFour'] = license_record['ssn'][-4:]
        license_record['providerId'] = uuid4()
        del license_record['ssn']

        result = LicenseIngestSchema().load({'compact': 'socw', 'jurisdiction': 'oh', **license_record})

        self.assertNotIn('previousProviderId', result)


class TestLicenseOpenSearchDocumentSchema(TstLambdas):
    """Tests for LicenseOpenSearchDocumentSchema which extends LicenseGeneralResponseSchema with dateOfBirth."""

    def _make_license_data(self, *, license_status='active', date_of_expiration='2100-01-01'):
        """Create valid license data including dateOfBirth for testing."""
        return {
            'providerId': 'a4182428-d061-701c-82e5-a3d1d547d797',
            'type': 'license',
            'dateOfUpdate': '2024-01-01T00:00:00+00:00',
            'compact': 'socw',
            'jurisdiction': 'oh',
            'licenseType': 'licensed clinical social worker',
            'licenseScope': 'single-state',
            'licenseStatus': license_status,
            'jurisdictionUploadedLicenseStatus': 'active',
            'compactEligibility': 'eligible',
            'jurisdictionUploadedCompactEligibility': 'eligible',
            'givenName': 'John',
            'familyName': 'Doe',
            'dateOfIssuance': '2024-01-01',
            'dateOfExpiration': date_of_expiration,
            'homeAddressStreet1': '123 Main St',
            'homeAddressCity': 'Columbus',
            'homeAddressState': 'OH',
            'homeAddressPostalCode': '43215',
            'licenseNumber': 'LIC12345',
            'dateOfBirth': '1985-06-06',
        }

    def test_includes_date_of_birth(self):
        """LicenseOpenSearchDocumentSchema should include dateOfBirth in the loaded output."""
        from cc_common.data_model.schema.license.api import LicenseOpenSearchDocumentSchema

        license_data = self._make_license_data()
        result = LicenseOpenSearchDocumentSchema().load(license_data)

        self.assertEqual('1985-06-06', result['dateOfBirth'])

    def test_retains_all_general_response_fields(self):
        """LicenseOpenSearchDocumentSchema should retain all fields from LicenseGeneralResponseSchema."""
        from cc_common.data_model.schema.license.api import LicenseOpenSearchDocumentSchema

        license_data = self._make_license_data()
        result = LicenseOpenSearchDocumentSchema().load(license_data)

        for field in [
            'providerId',
            'type',
            'dateOfUpdate',
            'compact',
            'jurisdiction',
            'licenseType',
            'licenseScope',
            'licenseStatus',
            'licenseNumber',
            'givenName',
            'familyName',
            'dateOfIssuance',
            'dateOfExpiration',
            'homeAddressStreet1',
            'homeAddressCity',
            'homeAddressState',
            'homeAddressPostalCode',
        ]:
            self.assertIn(field, result, f'Expected field {field} to be in loaded result')

    def test_expired_license_status_corrected_to_inactive(self):
        """LicenseOpenSearchDocumentSchema should inherit expiration status logic from LicenseExpirationStatusMixin."""
        from cc_common.data_model.schema.license.api import LicenseOpenSearchDocumentSchema

        license_data = self._make_license_data(license_status='active', date_of_expiration='2020-01-01')
        result = LicenseOpenSearchDocumentSchema().load(license_data)

        self.assertEqual('inactive', result['licenseStatus'])

    def test_strips_fields_not_in_schema(self):
        """LicenseOpenSearchDocumentSchema should strip fields not defined in the schema (ForgivingSchema behavior)."""
        from cc_common.data_model.schema.license.api import LicenseOpenSearchDocumentSchema

        license_data = self._make_license_data()
        license_data['ssnLastFour'] = '1234'

        result = LicenseOpenSearchDocumentSchema().load(license_data)

        self.assertNotIn('ssnLastFour', result)

    def test_strips_non_searchable_upload_fields(self):
        """country, altFamilyName, and militaryStatus are returned by the API but not indexed."""
        from cc_common.data_model.schema.license.api import LicenseOpenSearchDocumentSchema

        license_data = self._make_license_data()
        license_data['country'] = 'United States'
        license_data['altFamilyName'] = 'García'
        license_data['militaryStatus'] = True

        result = LicenseOpenSearchDocumentSchema().load(license_data)

        self.assertNotIn('country', result)
        self.assertNotIn('altFamilyName', result)
        self.assertNotIn('militaryStatus', result)


class TestLicenseGeneralResponseSchemaExpirationCheck(TstLambdas):
    """
    Tests for the LicenseExpirationStatusMixin applied to LicenseGeneralResponseSchema.

    This mixin corrects stale 'licenseStatus' values when loading license data from sources
    like OpenSearch where the status may not have been updated after expiration.
    """

    def _make_license_data(self, *, license_status='active', date_of_expiration='2100-01-01'):
        """Create minimal valid license data for testing."""
        return {
            'providerId': 'a4182428-d061-701c-82e5-a3d1d547d797',
            'type': 'license',
            'dateOfUpdate': '2024-01-01T00:00:00+00:00',
            'compact': 'socw',
            'jurisdiction': 'oh',
            'licenseType': 'licensed clinical social worker',
            'licenseScope': 'single-state',
            'licenseStatus': license_status,
            'jurisdictionUploadedLicenseStatus': 'active',
            'compactEligibility': 'eligible',
            'jurisdictionUploadedCompactEligibility': 'eligible',
            'givenName': 'John',
            'familyName': 'Doe',
            'dateOfIssuance': '2024-01-01',
            'dateOfExpiration': date_of_expiration,
            'homeAddressStreet1': '123 Main St',
            'homeAddressCity': 'Columbus',
            'homeAddressState': 'OH',
            'homeAddressPostalCode': '43215',
            'licenseNumber': 'LIC12345',
        }

    def test_expired_license_status_corrected_to_inactive(self):
        """When licenseStatus is 'active' but dateOfExpiration is in the past, licenseStatus becomes 'inactive'."""
        from cc_common.data_model.schema.license.api import LicenseGeneralResponseSchema

        license_data = self._make_license_data(
            license_status='active',
            date_of_expiration='2020-01-01',  # Expired
        )

        result = LicenseGeneralResponseSchema().load(license_data)

        self.assertEqual('inactive', result['licenseStatus'])

    def test_unexpired_license_status_remains_active(self):
        """When licenseStatus is 'active' and dateOfExpiration is in the future, licenseStatus stays 'active'."""
        from cc_common.data_model.schema.license.api import LicenseGeneralResponseSchema

        license_data = self._make_license_data(
            license_status='active',
            date_of_expiration='2100-01-01',  # Far in the future
        )

        result = LicenseGeneralResponseSchema().load(license_data)

        self.assertEqual('active', result['licenseStatus'])

    def test_already_inactive_license_status_remains_inactive(self):
        """When licenseStatus is already 'inactive', it stays 'inactive' regardless of expiration."""
        from cc_common.data_model.schema.license.api import LicenseGeneralResponseSchema

        license_data = self._make_license_data(
            license_status='inactive',
            date_of_expiration='2100-01-01',  # Not expired, but status is inactive
        )

        result = LicenseGeneralResponseSchema().load(license_data)

        self.assertEqual('inactive', result['licenseStatus'])

    @patch('cc_common.config._Config.current_standard_datetime', datetime.fromisoformat('2024-11-09T03:59:59+00:00'))
    def test_license_status_active_right_before_expiration_utc_minus_four(self):
        """License status remains 'active' right before midnight UTC-4 on expiration day."""
        from cc_common.data_model.schema.license.api import LicenseGeneralResponseSchema

        license_data = self._make_license_data(
            license_status='active',
            date_of_expiration='2024-11-08',  # Expires at midnight UTC-4 on Nov 9
        )

        result = LicenseGeneralResponseSchema().load(license_data)

        self.assertEqual('active', result['licenseStatus'])

    @patch('cc_common.config._Config.current_standard_datetime', datetime.fromisoformat('2024-11-09T04:00:00+00:00'))
    def test_license_status_corrected_to_inactive_at_expiration_utc_minus_four(self):
        """License status corrected to 'inactive' at midnight UTC-4 on the day after expiration."""
        from cc_common.data_model.schema.license.api import LicenseGeneralResponseSchema

        license_data = self._make_license_data(
            license_status='active',
            date_of_expiration='2024-11-08',  # Expired at midnight UTC-4 on Nov 9
        )

        result = LicenseGeneralResponseSchema().load(license_data)

        self.assertEqual('inactive', result['licenseStatus'])


class TestLicenseRecordFieldOwnership(TstLambdas):
    """
    Guards the contract behind SYSTEM_OWNED_LICENSE_FIELDS.

    A license upload writes the whole record, so any field the upload cannot supply is dropped unless the
    ingest handler carries it forward. This test fails if a new field is added to the license record without
    deciding which side of that line it falls on.
    """

    # Regenerated from other fields by LicenseRecordSchema's pre_dump hooks on every write, and dropped
    # from the loaded record by its post_load hook - so there is never anything to preserve.
    GENERATED_ON_WRITE = {
        'pk',
        'sk',
        'licenseGSIPK',
        'licenseGSISK',
        'licenseUploadDateGSIPK',
        'licenseUploadDateGSISK',
    }
    # Stamped fresh by BaseRecordSchema on every write.
    STAMPED_ON_WRITE = {'type', 'dateOfUpdate'}
    # Calculated when a record is loaded and stripped again before it is written, so they are never stored.
    CALCULATED_ON_LOAD = {'licenseStatus', 'compactEligibility'}

    def test_every_field_the_upload_cannot_supply_is_accounted_for(self):
        from cc_common.data_model.schema.license.ingest import LicenseIngestSchema
        from cc_common.data_model.schema.license.record import (
            SYSTEM_OWNED_LICENSE_FIELDS,
            LicenseRecordSchema,
        )

        not_suppliable_by_upload = set(LicenseRecordSchema().fields) - set(LicenseIngestSchema().fields)
        unaccounted_for = (
            not_suppliable_by_upload
            - self.GENERATED_ON_WRITE
            - self.STAMPED_ON_WRITE
            - self.CALCULATED_ON_LOAD
            - SYSTEM_OWNED_LICENSE_FIELDS
        )

        self.assertEqual(
            set(),
            unaccounted_for,
            f'New license record field(s) {sorted(unaccounted_for)} cannot be supplied by a license upload, '
            'so a routine re-upload will silently drop them. Decide which they are and add them to the right '
            'place: SYSTEM_OWNED_LICENSE_FIELDS (in schema/license/record.py) if the system owns the value '
            'and it must survive an upload, or one of the GENERATED_ON_WRITE / STAMPED_ON_WRITE / '
            'CALCULATED_ON_LOAD sets in this test if the field is rebuilt or discarded on every write.',
        )

    def test_no_preserved_field_can_be_supplied_by_an_upload(self):
        """A preserved field that a state can also send would be frozen at its first value forever, since
        the carry-forward would overwrite whatever the upload provided.
        """
        from cc_common.data_model.schema.license.ingest import LicenseIngestSchema
        from cc_common.data_model.schema.license.record import SYSTEM_OWNED_LICENSE_FIELDS

        uploadable_but_preserved = SYSTEM_OWNED_LICENSE_FIELDS & set(LicenseIngestSchema().fields)

        self.assertEqual(
            set(),
            uploadable_but_preserved,
            f'{sorted(uploadable_but_preserved)} can be supplied by a license upload, so preserving it would '
            'pin it at its existing value and prevent a state from ever changing it. Remove it from '
            'SYSTEM_OWNED_LICENSE_FIELDS.',
        )


class TestOptionalLicenseUploadFieldsOnResponses(TstLambdas):
    def _license_data(self):
        return {
            'providerId': 'a4182428-d061-701c-82e5-a3d1d547d797',
            'type': 'license',
            'dateOfUpdate': '2024-01-01T00:00:00+00:00',
            'compact': 'socw',
            'jurisdiction': 'oh',
            'licenseType': 'licensed clinical social worker',
            'licenseScope': 'single-state',
            'licenseStatus': 'active',
            'jurisdictionUploadedLicenseStatus': 'active',
            'compactEligibility': 'eligible',
            'jurisdictionUploadedCompactEligibility': 'eligible',
            'givenName': 'John',
            'familyName': 'Doe',
            'altFamilyName': 'García',
            'dateOfIssuance': '2024-01-01',
            'dateOfExpiration': '2100-01-01',
            'homeAddressStreet1': '123 Main St',
            'homeAddressCity': 'Columbus',
            'homeAddressState': 'OH',
            'homeAddressPostalCode': '43215',
            'country': 'United States',
            'licenseNumber': 'LIC12345',
            'militaryStatus': True,
        }

    def test_staff_and_public_responses_include_the_fields(self):
        from cc_common.data_model.schema.license.api import (
            LicenseGeneralResponseSchema,
            LicensePublicResponseSchema,
            LicenseReadPrivateResponseSchema,
            LicenseReportResponseSchema,
        )

        license_data = self._license_data()
        for schema in (
            LicenseGeneralResponseSchema(),
            LicenseReadPrivateResponseSchema(),
            LicensePublicResponseSchema(),
            LicenseReportResponseSchema(),
        ):
            result = schema.load(license_data)
            self.assertEqual('United States', result['country'])
            self.assertEqual('García', result['altFamilyName'])
            self.assertIs(True, result['militaryStatus'])

    def test_public_response_keeps_the_fields_when_other_staff_fields_are_stripped(self):
        from cc_common.data_model.schema.license.api import LicensePublicResponseSchema

        license_data = self._license_data()
        license_data['emailAddress'] = 'person@example.com'
        license_data['ssnLastFour'] = '1234'

        result = LicensePublicResponseSchema().load(license_data)

        self.assertEqual('United States', result['country'])
        self.assertNotIn('emailAddress', result)
        self.assertNotIn('ssnLastFour', result)
