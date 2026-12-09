# ruff: noqa: SLF001 private-member
from datetime import UTC, date, datetime
from unittest.mock import MagicMock, patch

from tests import TstLambdas

DEFAULT_PROVIDER_ID_STR = '89a6377e-c3a5-40e5-bca5-317ec854c570'


def _license_pair_overrides(
    jurisdiction: str,
    license_type: str,
    *,
    single_extra: dict | None = None,
    multi_extra: dict | None = None,
    date_of_expiration: date = date(2026, 4, 4),
):
    """Return [single-state, multi-state] override dicts for the same jurisdiction and license type."""
    from cc_common.data_model.schema.common import CompactEligibilityStatus, LicenseScopeEnum

    license_type_slug = license_type.replace(' ', '-')[:12]
    single = {
        'jurisdiction': jurisdiction,
        'licenseType': license_type,
        'licenseScope': LicenseScopeEnum.SINGLE_STATE,
        'compactEligibility': CompactEligibilityStatus.ELIGIBLE,
        'dateOfExpiration': date_of_expiration,
        'licenseNumber': f'{jurisdiction.upper()}-{license_type_slug}-SS',
    }
    multi = {
        'jurisdiction': jurisdiction,
        'licenseType': license_type,
        'licenseScope': LicenseScopeEnum.MULTI_STATE,
        'compactEligibility': CompactEligibilityStatus.ELIGIBLE,
        'dateOfExpiration': date_of_expiration,
        'licenseNumber': f'{jurisdiction.upper()}-{license_type_slug}-MS',
    }
    if single_extra:
        single.update(single_extra)
    if multi_extra:
        multi.update(multi_extra)
    return [single, multi]


def _privilege_row(
    privilege_jurisdiction: str,
    license_jurisdiction: str,
    license_type: str,
    *,
    date_of_expiration: date = date(2026, 4, 4),
    status: str = 'active',
    adverse_actions=None,
    investigations=None,
    investigation_status=None,
):
    row = {
        'administratorSetStatus': 'active',
        'adverseActions': adverse_actions if adverse_actions else [],
        'compact': 'socw',
        'dateOfExpiration': date_of_expiration,
        'investigations': investigations if investigations else [],
        'jurisdiction': privilege_jurisdiction,
        'licenseJurisdiction': license_jurisdiction,
        'licenseType': license_type,
        'providerId': DEFAULT_PROVIDER_ID_STR,
        'status': status,
        'type': 'privilege',
    }
    if investigation_status is not None:
        row['investigationStatus'] = investigation_status
    return row


def _opensearch_license_snippets(docs: list[dict]) -> list[dict]:
    """Stable per-license summary for OpenSearch document assertions."""
    return sorted(
        [
            {
                'jurisdiction': doc['licenses'][0]['jurisdiction'],
                'licenseScope': doc['licenses'][0]['licenseScope'],
                'licenseType': doc['licenses'][0]['licenseType'],
                'privileges': doc['privileges'],
            }
            for doc in docs
        ],
        key=lambda item: (item['licenseType'], item['jurisdiction'], item['licenseScope']),
    )


@patch('cc_common.config._Config.expiration_resolution_date', date(2025, 6, 1))
class TestGeneratePrivilegesForProvider(TstLambdas):
    """Tests for ProviderUserRecords.generate_privileges_for_provider()."""

    def _make_provider_records(self, provider_overrides=None, license_overrides_list=None):
        """Build list of provider + license (and optional other) records as dicts for ProviderUserRecords."""
        from common_test.test_data_generator import TestDataGenerator

        if license_overrides_list is None:
            license_overrides_list = []

        provider = TestDataGenerator.generate_default_provider(provider_overrides)
        provider_record = provider.serialize_to_database_record()
        records = [provider_record]
        for overrides in license_overrides_list:
            test_license = TestDataGenerator.generate_default_license(overrides)
            records.append(test_license.serialize_to_database_record())
        return records

    def _patch_config_for_privilege_generation(self, live_compact_jurisdictions=None):
        """Patch config used by provider_record_util for privilege generation.

        By default, we set the list of live compact jurisdictions to ['al', 'ky', 'oh'].

        We also set the mock current date to 2025-06-01. The license expiration date is set to 2025-04-04, so
        if the test does not override this the license will be expired and therefore inactive.

        live_compact_jurisdictions: dict[compact, list[jurisdiction_str]], e.g. {'socw': ['al', 'ky', 'oh']}.
        """
        if live_compact_jurisdictions is None:
            live_compact_jurisdictions = {'socw': ['al', 'ky', 'oh']}
        mock_config = MagicMock()
        mock_config.live_compact_jurisdictions = live_compact_jurisdictions
        mock_config.live_compact_jurisdiction_dates = {}
        mock_config.license_type_abbreviations = {
            'socw': {
                'licensed clinical social worker': 'lcsw',
                'licensed master social worker': 'lmsw',
                'licensed bachelors social worker': 'lbsw',
            }
        }
        return patch('cc_common.data_model.provider_record_util.config', mock_config)

    def test_returns_empty_list_when_no_licenses(self):
        """If provider has no license records, generate_privileges_for_provider returns empty list."""
        from cc_common.data_model.provider_record_util import ProviderUserRecords

        records = self._make_provider_records()
        with self._patch_config_for_privilege_generation():
            provider_user_records = ProviderUserRecords(records)
            result = provider_user_records.generate_privileges_for_provider()
        self.assertEqual(result, [])

    def test_skips_ineligible_license_type(self):
        """If the selected home license for a type is not compact-eligible, no privileges for that type."""
        from cc_common.data_model.provider_record_util import ProviderUserRecords
        from cc_common.data_model.schema.common import CompactEligibilityStatus

        records = self._make_provider_records(
            license_overrides_list=[
                {
                    'jurisdiction': 'oh',
                    'jurisdictionUploadedCompactEligibility': CompactEligibilityStatus.INELIGIBLE,
                    'dateOfExpiration': date(2026, 4, 4),
                }
            ]
        )
        with self._patch_config_for_privilege_generation():
            provider_user_records = ProviderUserRecords(records)
            result = provider_user_records.generate_privileges_for_provider()
        self.assertEqual(result, [])

    def test_one_eligible_license_generates_privileges_excluding_home(self):
        """One eligible multi-state license in oh with paired single-state: privileges for al and ky only."""
        from cc_common.data_model.provider_record_util import ProviderUserRecords

        expiration = date(2026, 2, 28)
        license_type = 'licensed clinical social worker'
        records = self._make_provider_records(
            license_overrides_list=_license_pair_overrides(
                'oh',
                license_type,
                date_of_expiration=expiration,
            )
        )
        with self._patch_config_for_privilege_generation():
            provider_user_records = ProviderUserRecords(records)
            result = provider_user_records.generate_privileges_for_provider()
        self.assertEqual(
            [
                _privilege_row('al', 'oh', license_type, date_of_expiration=expiration),
                _privilege_row('ky', 'oh', license_type, date_of_expiration=expiration),
            ],
            result,
        )

    def test_generated_privileges_exclude_jurisdictions_that_do_not_recognize_license_type(self):
        """Several jurisdictions do not recognize certain license types. The privilege generation
        should exclude jurisdictions that do not recognize the license type."""
        from cc_common.data_model.provider_record_util import ProviderUserRecords

        expiration = date(2026, 2, 28)
        # WA and CO do not recognize the bachelors license type
        live_jurisdictions = {'socw': ['al', 'co', 'wa', 'oh']}
        lbsw_type = 'licensed bachelors social worker'

        lbsw_records = self._make_provider_records(
            license_overrides_list=_license_pair_overrides(
                'al',
                lbsw_type,
                date_of_expiration=expiration,
            )
        )
        with self._patch_config_for_privilege_generation(live_jurisdictions):
            lbsw_result = ProviderUserRecords(lbsw_records).generate_privileges_for_provider()

        self.assertEqual(
            [_privilege_row('oh', 'al', lbsw_type, date_of_expiration=expiration)],
            lbsw_result,
        )
        self.assertEqual(
            {'oh'},
            {privilege['jurisdiction'] for privilege in lbsw_result},
        )

    def test_same_license_type_in_two_states_uses_most_recently_issued(self):
        """Same license type in al and oh: most recently issued multi-state is home."""
        from cc_common.data_model.provider_record_util import ProviderUserRecords

        license_type = 'licensed clinical social worker'
        records = self._make_provider_records(
            license_overrides_list=[
                *_license_pair_overrides(
                    'al',
                    license_type,
                    single_extra={'dateOfIssuance': date(2023, 1, 1)},
                    multi_extra={'dateOfIssuance': date(2023, 1, 1)},
                ),
                *_license_pair_overrides(
                    'oh',
                    license_type,
                    single_extra={'dateOfIssuance': date(2024, 6, 1)},
                    multi_extra={'dateOfIssuance': date(2024, 6, 1)},
                ),
            ]
        )
        with self._patch_config_for_privilege_generation():
            provider_user_records = ProviderUserRecords(records)
            result = provider_user_records.generate_privileges_for_provider()
        self.assertEqual(
            [
                _privilege_row(
                    privilege_jurisdiction='al',
                    license_jurisdiction='oh',
                    license_type=license_type,
                    date_of_expiration=date(2026, 4, 4),
                ),
                _privilege_row(
                    privilege_jurisdiction='ky',
                    license_jurisdiction='oh',
                    license_type=license_type,
                    date_of_expiration=date(2026, 4, 4),
                ),
            ],
            result,
        )

    def test_privileges_are_associated_with_license_most_recently_renewed_when_multiple_licenses_present(self):
        """When multiple licenses of same type have different renewal dates, most recently renewed is home."""
        from cc_common.data_model.provider_record_util import ProviderUserRecords

        oh_expiration = date(2026, 4, 4)
        license_type = 'licensed clinical social worker'
        records = self._make_provider_records(
            license_overrides_list=[
                *_license_pair_overrides(
                    'al',
                    license_type,
                    single_extra={
                        'dateOfIssuance': date(2020, 1, 1),
                        'dateOfRenewal': date(2023, 6, 1),
                    },
                    multi_extra={
                        'dateOfIssuance': date(2020, 1, 1),
                        'dateOfRenewal': date(2023, 6, 1),
                    },
                ),
                *_license_pair_overrides(
                    'oh',
                    license_type,
                    date_of_expiration=oh_expiration,
                    single_extra={
                        'dateOfIssuance': date(2020, 1, 1),
                        'dateOfRenewal': date(2024, 6, 1),
                    },
                    multi_extra={
                        'dateOfIssuance': date(2020, 1, 1),
                        'dateOfRenewal': date(2024, 6, 1),
                    },
                ),
            ]
        )
        with self._patch_config_for_privilege_generation():
            provider_user_records = ProviderUserRecords(records)
            result = provider_user_records.generate_privileges_for_provider()
        self.assertEqual(
            [
                _privilege_row(
                    privilege_jurisdiction='al',
                    license_jurisdiction='oh',
                    license_type=license_type,
                    date_of_expiration=oh_expiration,
                ),
                _privilege_row(
                    privilege_jurisdiction='ky',
                    license_jurisdiction='oh',
                    license_type=license_type,
                    date_of_expiration=oh_expiration,
                ),
            ],
            result,
        )

    def test_privileges_are_associated_with_license_most_recently_issued_when_multiple_licenses_present_no_renewal(
        self,
    ):
        """When multiple licenses of same type have no renewal date, most recently issued is home."""
        from cc_common.data_model.provider_record_util import ProviderUserRecords

        license_type = 'licensed clinical social worker'
        records = self._make_provider_records(
            license_overrides_list=[
                *_license_pair_overrides(
                    'al',
                    license_type,
                    single_extra={'dateOfIssuance': date(2025, 1, 1)},
                    multi_extra={'dateOfIssuance': date(2025, 1, 1)},
                ),
                *_license_pair_overrides(
                    'oh',
                    license_type,
                    single_extra={'dateOfIssuance': date(2024, 6, 1)},
                    multi_extra={'dateOfIssuance': date(2024, 6, 1)},
                ),
            ]
        )
        # Remove dateOfRenewal so both licenses use only issuance for selection (schema allows omitted field)
        for rec in records[1:]:
            rec.pop('dateOfRenewal', None)
        with self._patch_config_for_privilege_generation():
            provider_user_records = ProviderUserRecords(records)
            result = provider_user_records.generate_privileges_for_provider()
        self.assertEqual(
            [
                _privilege_row(
                    privilege_jurisdiction='ky',
                    license_jurisdiction='al',
                    license_type=license_type,
                    date_of_expiration=date(2026, 4, 4),
                ),
                _privilege_row(
                    privilege_jurisdiction='oh',
                    license_jurisdiction='al',
                    license_type=license_type,
                    date_of_expiration=date(2026, 4, 4),
                ),
            ],
            result,
        )

    def test_multiple_license_types_generate_privileges_for_both(self):
        """Licensed Clinical Social Worker in al and licensed master social worker in oh:
        privileges for both types across active jurisdictions."""
        from cc_common.data_model.provider_record_util import ProviderUserRecords

        lcsw = 'licensed clinical social worker'
        lmsw = 'licensed master social worker'
        records = self._make_provider_records(
            license_overrides_list=[
                *_license_pair_overrides('al', lcsw),
                *_license_pair_overrides('oh', lmsw),
            ]
        )
        with self._patch_config_for_privilege_generation():
            provider_user_records = ProviderUserRecords(records)
            result = provider_user_records.generate_privileges_for_provider()
        self.assertEqual(
            [
                _privilege_row(
                    privilege_jurisdiction='ky',
                    license_jurisdiction='al',
                    license_type=lcsw,
                    date_of_expiration=date(2026, 4, 4),
                ),
                _privilege_row(
                    privilege_jurisdiction='oh',
                    license_jurisdiction='al',
                    license_type=lcsw,
                    date_of_expiration=date(2026, 4, 4),
                ),
                _privilege_row(
                    privilege_jurisdiction='al',
                    license_jurisdiction='oh',
                    license_type=lmsw,
                    date_of_expiration=date(2026, 4, 4),
                ),
                _privilege_row(
                    privilege_jurisdiction='ky',
                    license_jurisdiction='oh',
                    license_type=lmsw,
                    date_of_expiration=date(2026, 4, 4),
                ),
            ],
            result,
        )

    def test_privileges_not_generated_when_license_expired(self):
        """When home license is expired (before resolution date), no privileges are generated."""
        from cc_common.data_model.provider_record_util import ProviderUserRecords
        from cc_common.data_model.schema.common import CompactEligibilityStatus

        records = self._make_provider_records(
            license_overrides_list=[
                {
                    'jurisdiction': 'oh',
                    'compactEligibility': CompactEligibilityStatus.ELIGIBLE,
                    'dateOfExpiration': date(2024, 1, 1),
                }
            ]
        )
        with self._patch_config_for_privilege_generation():
            provider_user_records = ProviderUserRecords(records)
            result = provider_user_records.generate_privileges_for_provider()
        self.assertEqual(result, [])

    def test_status_active_when_privilege_not_encumbered(self):
        """When privilege is not encumbered, its status should be active."""
        from cc_common.data_model.provider_record_util import ProviderUserRecords

        license_type = 'licensed clinical social worker'
        records = self._make_provider_records(license_overrides_list=_license_pair_overrides('oh', license_type))
        with self._patch_config_for_privilege_generation():
            provider_user_records = ProviderUserRecords(records)
            result = provider_user_records.generate_privileges_for_provider()
        self.assertEqual(
            [
                _privilege_row(
                    privilege_jurisdiction='al',
                    license_jurisdiction='oh',
                    license_type=license_type,
                    date_of_expiration=date(2026, 4, 4),
                    status='active',
                ),
                _privilege_row(
                    privilege_jurisdiction='ky',
                    license_jurisdiction='oh',
                    license_type=license_type,
                    date_of_expiration=date(2026, 4, 4),
                    status='active',
                ),
            ],
            result,
        )

    def test_status_inactive_when_privilege_encumbered(self):
        """When there is an unlifted adverse action in the privilege jurisdiction,
        privilege status should be inactive."""
        from cc_common.data_model.provider_record_util import ProviderUserRecords

        license_type = 'licensed clinical social worker'
        records = self._make_provider_records(license_overrides_list=_license_pair_overrides('oh', license_type))
        privilege_aa = self.test_data_generator.generate_default_adverse_action(value_overrides={'jurisdiction': 'al'})
        records.append(privilege_aa.serialize_to_database_record())
        with self._patch_config_for_privilege_generation():
            provider_user_records = ProviderUserRecords(records)
            result = provider_user_records.generate_privileges_for_provider()
        self.assertEqual(
            [
                _privilege_row(
                    privilege_jurisdiction='al',
                    license_jurisdiction='oh',
                    license_type=license_type,
                    date_of_expiration=date(2026, 4, 4),
                    status='inactive',
                    adverse_actions=[privilege_aa.to_dict()],
                ),
                _privilege_row(
                    privilege_jurisdiction='ky',
                    license_jurisdiction='oh',
                    license_type=license_type,
                    date_of_expiration=date(2026, 4, 4),
                    status='active',
                ),
            ],
            result,
        )

    def test_open_investigation_included_and_investigation_status_set(self):
        """If there is an open investigation against a privilege jurisdiction, it is included
        in the privilege's investigations list and investigationStatus is underInvestigation."""
        from cc_common.data_model.provider_record_util import ProviderUserRecords
        from cc_common.data_model.schema.common import InvestigationStatusEnum

        license_type = 'licensed clinical social worker'
        records = self._make_provider_records(license_overrides_list=_license_pair_overrides('oh', license_type))
        open_investigation = self.test_data_generator.generate_default_investigation(
            value_overrides={
                'jurisdiction': 'al',
                'licenseTypeAbbreviation': 'lcsw',
                'licenseType': license_type,
                'investigationAgainst': 'privilege',
            }
        )
        investigation_dict = open_investigation.serialize_to_database_record()
        records.append(investigation_dict)
        with self._patch_config_for_privilege_generation():
            provider_user_records = ProviderUserRecords(records)
            result = provider_user_records.generate_privileges_for_provider()
        self.assertEqual(
            [
                _privilege_row(
                    privilege_jurisdiction='al',
                    license_jurisdiction='oh',
                    license_type=license_type,
                    date_of_expiration=date(2026, 4, 4),
                    status='active',
                    investigations=[open_investigation.to_dict()],
                    investigation_status=InvestigationStatusEnum.UNDER_INVESTIGATION.value,
                ),
                _privilege_row('ky', 'oh', license_type, status='active'),
            ],
            result,
        )

    def test_returns_privilege_when_home_ineligible_and_privilege_adverse_action_matches(self):
        """Ineligible home license still yields a privilege row when a privilege AA matches that jurisdiction."""
        from cc_common.data_model.provider_record_util import ProviderUserRecords
        from cc_common.data_model.schema.common import CompactEligibilityStatus

        license_type = 'licensed clinical social worker'
        records = self._make_provider_records(
            license_overrides_list=_license_pair_overrides(
                'oh',
                license_type,
                multi_extra={'jurisdictionUploadedCompactEligibility': CompactEligibilityStatus.INELIGIBLE},
            )
        )
        privilege_aa = self.test_data_generator.generate_default_adverse_action(value_overrides={'jurisdiction': 'al'})
        records.append(privilege_aa.serialize_to_database_record())
        with self._patch_config_for_privilege_generation():
            provider_user_records = ProviderUserRecords(records)
            result = provider_user_records.generate_privileges_for_provider()
        self.assertEqual(
            [
                _privilege_row(
                    'al',
                    'oh',
                    license_type,
                    status='inactive',
                    adverse_actions=[privilege_aa.to_dict()],
                ),
            ],
            result,
        )

    def test_returns_privilege_when_home_ineligible_and_open_privilege_investigation_matches(self):
        """Ineligible home license still yields a privilege row when an open privilege investigation matches."""
        from cc_common.data_model.provider_record_util import ProviderUserRecords
        from cc_common.data_model.schema.common import CompactEligibilityStatus, InvestigationStatusEnum

        license_type = 'licensed clinical social worker'
        records = self._make_provider_records(
            license_overrides_list=_license_pair_overrides(
                'oh',
                license_type,
                multi_extra={'jurisdictionUploadedCompactEligibility': CompactEligibilityStatus.INELIGIBLE},
            )
        )
        open_investigation = self.test_data_generator.generate_default_investigation(
            value_overrides={
                'jurisdiction': 'al',
                'licenseTypeAbbreviation': 'lcsw',
                'licenseType': license_type,
                'investigationAgainst': 'privilege',
            }
        )
        records.append(open_investigation.serialize_to_database_record())
        with self._patch_config_for_privilege_generation():
            provider_user_records = ProviderUserRecords(records)
            result = provider_user_records.generate_privileges_for_provider()
        self.assertEqual(
            [
                _privilege_row(
                    'al',
                    'oh',
                    license_type,
                    status='inactive',
                    investigations=[open_investigation.to_dict()],
                    investigation_status=InvestigationStatusEnum.UNDER_INVESTIGATION.value,
                ),
            ],
            result,
        )

    def test_privileges_assigned_only_to_home_license_document(self):
        """Privileges use the most recent multi-state license when paired with single-state in that jurisdiction."""
        from cc_common.data_model.provider_record_util import ProviderUserRecords
        from cc_common.data_model.schema.common import CompactEligibilityStatus, LicenseScopeEnum

        license_type = 'licensed clinical social worker'
        records = self._make_provider_records(
            license_overrides_list=[
                {
                    'jurisdiction': 'al',
                    'licenseType': license_type,
                    'dateOfExpiration': date(2026, 4, 4),
                    'compactEligibility': CompactEligibilityStatus.ELIGIBLE,
                    'licenseScope': LicenseScopeEnum.SINGLE_STATE,
                    'dateOfIssuance': date(2023, 1, 1),
                },
                {
                    'jurisdiction': 'al',
                    'licenseType': license_type,
                    'dateOfExpiration': date(2026, 4, 4),
                    'compactEligibility': CompactEligibilityStatus.ELIGIBLE,
                    'licenseScope': LicenseScopeEnum.MULTI_STATE,
                    'dateOfIssuance': date(2023, 1, 1),
                },
                {
                    'jurisdiction': 'oh',
                    'licenseType': license_type,
                    'dateOfExpiration': date(2026, 4, 4),
                    'licenseScope': LicenseScopeEnum.SINGLE_STATE,
                    'compactEligibility': CompactEligibilityStatus.ELIGIBLE,
                    'dateOfIssuance': date(2024, 6, 1),
                },
                {
                    'jurisdiction': 'oh',
                    'licenseType': license_type,
                    'dateOfExpiration': date(2026, 4, 4),
                    'compactEligibility': CompactEligibilityStatus.ELIGIBLE,
                    'licenseScope': LicenseScopeEnum.MULTI_STATE,
                    'dateOfIssuance': date(2024, 6, 1),
                },
            ]
        )
        with self._patch_config_for_privilege_generation():
            provider_user_records = ProviderUserRecords(records)
            privileges = provider_user_records.generate_privileges_for_provider()

        self.assertEqual(
            [
                _privilege_row('al', 'oh', license_type),
                _privilege_row('ky', 'oh', license_type),
            ],
            privileges,
        )

    def test_privileges_not_assigned_to_most_recent_multi_state_license_if_associated_single_state_license_ineligible(
        self,
    ):
        """Privileges should not be generated when the most recent multi-state license has a paired ineligible
        single-state license."""
        from cc_common.data_model.provider_record_util import ProviderUserRecords
        from cc_common.data_model.schema.common import CompactEligibilityStatus, LicenseScopeEnum

        license_type = 'licensed clinical social worker'
        records = self._make_provider_records(
            license_overrides_list=[
                {
                    'jurisdiction': 'al',
                    'licenseType': license_type,
                    'dateOfExpiration': date(2026, 4, 4),
                    'jurisdictionUploadedCompactEligibility': CompactEligibilityStatus.INELIGIBLE,
                    'licenseScope': LicenseScopeEnum.SINGLE_STATE,
                    'dateOfIssuance': date(2023, 1, 1),
                },
                {
                    'jurisdiction': 'al',
                    'licenseType': license_type,
                    'dateOfExpiration': date(2026, 4, 4),
                    'jurisdictionUploadedCompactEligibility': CompactEligibilityStatus.ELIGIBLE,
                    'licenseScope': LicenseScopeEnum.MULTI_STATE,
                    'dateOfIssuance': date(2023, 1, 1),
                },
                # this multi-state license is more recent, but does not have an associated single-state license
                # so it is not considered a home state license
                {
                    'jurisdiction': 'oh',
                    'licenseType': license_type,
                    'dateOfExpiration': date(2026, 4, 4),
                    'jurisdictionUploadedCompactEligibility': CompactEligibilityStatus.ELIGIBLE,
                    'licenseScope': LicenseScopeEnum.MULTI_STATE,
                    'dateOfIssuance': date(2024, 6, 1),
                },
            ]
        )
        with self._patch_config_for_privilege_generation():
            provider_user_records = ProviderUserRecords(records)
            privileges = provider_user_records.generate_privileges_for_provider()

        self.assertEqual([], privileges)

    def test_privileges_only_associated_with_most_recent_multi_state_license_with_active_single_state_license(self):
        """Privileges should be associated with the most recent multi-state license that has a paired
        active single-state license."""
        from cc_common.data_model.provider_record_util import ProviderUserRecords
        from cc_common.data_model.schema.common import CompactEligibilityStatus, LicenseScopeEnum

        license_type = 'licensed clinical social worker'
        records = self._make_provider_records(
            license_overrides_list=[
                {
                    'jurisdiction': 'al',
                    'licenseType': license_type,
                    'dateOfExpiration': date(2026, 4, 4),
                    'jurisdictionUploadedCompactEligibility': CompactEligibilityStatus.ELIGIBLE,
                    'licenseScope': LicenseScopeEnum.SINGLE_STATE,
                    'dateOfIssuance': date(2023, 1, 1),
                },
                {
                    'jurisdiction': 'al',
                    'licenseType': license_type,
                    'dateOfExpiration': date(2026, 4, 4),
                    'jurisdictionUploadedCompactEligibility': CompactEligibilityStatus.ELIGIBLE,
                    'licenseScope': LicenseScopeEnum.MULTI_STATE,
                    'dateOfIssuance': date(2023, 1, 1),
                },
                # this multi-state license is more recent, but does not have an associated single-state license
                # so it is not considered a home state license
                {
                    'jurisdiction': 'oh',
                    'licenseType': license_type,
                    'dateOfExpiration': date(2026, 4, 4),
                    'compactEligibility': CompactEligibilityStatus.ELIGIBLE,
                    'licenseScope': LicenseScopeEnum.MULTI_STATE,
                    'dateOfIssuance': date(2024, 6, 1),
                },
            ]
        )
        with self._patch_config_for_privilege_generation():
            provider_user_records = ProviderUserRecords(records)
            privileges = provider_user_records.generate_privileges_for_provider()

        self.assertEqual(
            [
                {
                    'administratorSetStatus': 'active',
                    'adverseActions': [],
                    'compact': 'socw',
                    'dateOfExpiration': date(2026, 4, 4),
                    'investigations': [],
                    'jurisdiction': 'ky',
                    'licenseJurisdiction': 'al',
                    'licenseType': 'licensed clinical social worker',
                    'providerId': '89a6377e-c3a5-40e5-bca5-317ec854c570',
                    'status': 'active',
                    'type': 'privilege',
                },
                {
                    'administratorSetStatus': 'active',
                    'adverseActions': [],
                    'compact': 'socw',
                    'dateOfExpiration': date(2026, 4, 4),
                    'investigations': [],
                    'jurisdiction': 'oh',
                    'licenseJurisdiction': 'al',
                    'licenseType': 'licensed clinical social worker',
                    'providerId': '89a6377e-c3a5-40e5-bca5-317ec854c570',
                    'status': 'active',
                    'type': 'privilege',
                },
            ],
            privileges,
        )

    def test_privileges_not_associated_with_home_multi_state_license_if_ineligible(self):
        """Privileges should not be returned if the most recent multi-state license that has a paired
        active single-state license is ineligible."""
        from cc_common.data_model.provider_record_util import ProviderUserRecords
        from cc_common.data_model.schema.common import CompactEligibilityStatus, LicenseScopeEnum

        license_type = 'licensed clinical social worker'
        records = self._make_provider_records(
            license_overrides_list=[
                {
                    'jurisdiction': 'al',
                    'licenseType': license_type,
                    'dateOfExpiration': date(2026, 4, 4),
                    'jurisdictionUploadedCompactEligibility': CompactEligibilityStatus.ELIGIBLE,
                    'licenseScope': LicenseScopeEnum.SINGLE_STATE,
                    'dateOfIssuance': date(2023, 1, 1),
                },
                {
                    'jurisdiction': 'al',
                    'licenseType': license_type,
                    'dateOfExpiration': date(2026, 4, 4),
                    'jurisdictionUploadedCompactEligibility': CompactEligibilityStatus.INELIGIBLE,
                    'licenseScope': LicenseScopeEnum.MULTI_STATE,
                    'dateOfIssuance': date(2023, 1, 1),
                },
                # this multi-state license is more recent, but does not have an associated single-state license
                # so it is not considered a home state license
                {
                    'jurisdiction': 'oh',
                    'licenseType': license_type,
                    'dateOfExpiration': date(2026, 4, 4),
                    'compactEligibility': CompactEligibilityStatus.ELIGIBLE,
                    'licenseScope': LicenseScopeEnum.MULTI_STATE,
                    'dateOfIssuance': date(2024, 6, 1),
                },
            ]
        )
        with self._patch_config_for_privilege_generation():
            provider_user_records = ProviderUserRecords(records)
            privileges = provider_user_records.generate_privileges_for_provider()

        self.assertEqual(
            [],
            privileges,
        )


class TestProviderRecordUtility(TstLambdas):
    def setUp(self):
        from cc_common.data_model.schema.common import ActiveInactiveStatus, CompactEligibilityStatus

        # Create a base license record that we'll modify for different test cases
        self.base_license = {
            'type': 'license',
            'compact': 'socw',
            'jurisdiction': 'oh',
            'licenseType': 'physician',
            'licenseNumber': '12345',
            'dateOfIssuance': '2024-01-01',
            'licenseScope': 'single-state',
            'licenseStatus': ActiveInactiveStatus.ACTIVE,
            'compactEligibility': CompactEligibilityStatus.ELIGIBLE,
        }

        # Create a base privilege record that we'll modify for different test cases
        self.base_privilege = {
            'dateOfUpdate': '2025-05-12T15:05:08+00:00',
            'type': 'privilege',
            'providerId': 'aa2e057d-6972-4a68-a55d-aad1c3d05278',
            'compact': 'socw',
            'jurisdiction': 'al',
            'licenseJurisdiction': 'ky',
            'licenseType': 'licensed clinical social worker',
            'dateOfIssuance': '2025-04-23T15:47:14+00:00',
            'dateOfRenewal': '2025-04-23T15:47:14+00:00',
            'dateOfExpiration': '2027-02-12',
            'attestations': [],
            'privilegeId': 'COS-AL-12',
            'administratorSetStatus': 'active',
            'status': 'active',
            'history': [],
            'adverseActions': [],
        }

    def test_find_best_license_date_of_issuance_preferred_when_no_renewal(self):
        """Test that find_best_license selects by most recent issuance."""
        from cc_common.data_model.provider_record_util import ProviderRecordUtility
        from cc_common.data_model.schema.common import CompactEligibilityStatus, LicenseScopeEnum

        licenses = [
            {
                **self.base_license,
                'dateOfIssuance': '2024-01-01',
                'compactEligibility': CompactEligibilityStatus.ELIGIBLE,
            },
            {
                **self.base_license,
                'dateOfIssuance': '2024-02-01',
                'compactEligibility': CompactEligibilityStatus.INELIGIBLE,
            },
        ]

        best_license = ProviderRecordUtility.find_most_recently_issued_or_renewed_license(
            licenses, LicenseScopeEnum.SINGLE_STATE
        )
        self.assertEqual(best_license['dateOfIssuance'], '2024-02-01')
        self.assertEqual(best_license['compactEligibility'], CompactEligibilityStatus.INELIGIBLE)

    def test_latest_renewed_license_selected_even_when_inactive(self):
        """Best license is the one renewed/issued most recently; status and eligibility are not considered."""
        from cc_common.data_model.provider_record_util import ProviderRecordUtility
        from cc_common.data_model.schema.common import ActiveInactiveStatus, CompactEligibilityStatus, LicenseScopeEnum

        # Active, compact-eligible but older renewal; inactive, ineligible but renewed most recently
        licenses = [
            {
                **self.base_license,
                'dateOfIssuance': '2023-01-01',
                'dateOfRenewal': '2024-01-01',
                'licenseStatus': ActiveInactiveStatus.ACTIVE,
                'compactEligibility': CompactEligibilityStatus.ELIGIBLE,
            },
            {
                **self.base_license,
                'dateOfIssuance': '2022-01-01',
                'dateOfRenewal': '2024-06-01',
                'licenseStatus': ActiveInactiveStatus.INACTIVE,
                'compactEligibility': CompactEligibilityStatus.INELIGIBLE,
            },
        ]

        best_license = ProviderRecordUtility.find_most_recently_issued_or_renewed_license(
            licenses, LicenseScopeEnum.SINGLE_STATE
        )
        self.assertEqual(best_license['dateOfRenewal'], '2024-06-01')
        self.assertEqual(best_license['licenseStatus'], ActiveInactiveStatus.INACTIVE)
        self.assertEqual(best_license['compactEligibility'], CompactEligibilityStatus.INELIGIBLE)

    def test_find_most_recent_returns_none_when_no_licenses(self):
        """Test that find_most_recently_issued_or_renewed_license returns None when no licenses are provided."""
        from cc_common.data_model.provider_record_util import ProviderRecordUtility
        from cc_common.data_model.schema.common import LicenseScopeEnum

        self.assertIsNone(
            ProviderRecordUtility.find_most_recently_issued_or_renewed_license([], LicenseScopeEnum.SINGLE_STATE)
        )

    def test_find_most_recent_filters_by_multi_state_scope(self):
        """Only multi-state licenses are considered when filtering by multi-state scope."""
        from cc_common.data_model.provider_record_util import ProviderRecordUtility
        from cc_common.data_model.schema.common import LicenseScopeEnum

        licenses = [
            {
                **self.base_license,
                'licenseScope': 'single-state',
                'dateOfIssuance': '2026-01-01',
                'dateOfRenewal': '2026-06-01',
            },
            {
                **self.base_license,
                'licenseScope': 'multi-state',
                'dateOfIssuance': '2010-01-01',
                'dateOfRenewal': '2020-01-01',
            },
            {
                **self.base_license,
                'licenseScope': 'multi-state',
                'dateOfIssuance': '2015-01-01',
                'dateOfRenewal': '2022-01-01',
            },
        ]

        best_license = ProviderRecordUtility.find_most_recently_issued_or_renewed_license(
            licenses, LicenseScopeEnum.MULTI_STATE
        )
        self.assertEqual('multi-state', best_license['licenseScope'])
        self.assertEqual('2022-01-01', best_license['dateOfRenewal'])

    def test_find_most_recent_filters_by_single_state_scope(self):
        """Only single-state licenses are considered when filtering by single-state scope."""
        from cc_common.data_model.provider_record_util import ProviderRecordUtility
        from cc_common.data_model.schema.common import LicenseScopeEnum

        licenses = [
            {
                **self.base_license,
                'licenseScope': 'multi-state',
                'dateOfIssuance': '2026-01-01',
                'dateOfRenewal': '2026-06-01',
            },
            {
                **self.base_license,
                'licenseScope': 'single-state',
                'dateOfIssuance': '2010-01-01',
                'dateOfRenewal': '2020-01-01',
            },
            {
                **self.base_license,
                'licenseScope': 'single-state',
                'dateOfIssuance': '2015-01-01',
                'dateOfRenewal': '2024-01-01',
            },
        ]

        best_license = ProviderRecordUtility.find_most_recently_issued_or_renewed_license(
            licenses, LicenseScopeEnum.SINGLE_STATE
        )
        self.assertEqual('single-state', best_license['licenseScope'])
        self.assertEqual('2024-01-01', best_license['dateOfRenewal'])

    def test_find_most_recent_returns_none_when_no_matching_scope(self):
        """Returns None when no licenses match the requested scope."""
        from cc_common.data_model.provider_record_util import ProviderRecordUtility
        from cc_common.data_model.schema.common import LicenseScopeEnum

        licenses = [{**self.base_license, 'licenseScope': 'single-state'}]

        self.assertIsNone(
            ProviderRecordUtility.find_most_recently_issued_or_renewed_license(licenses, LicenseScopeEnum.MULTI_STATE)
        )

    def test_find_most_recent_returns_none_for_empty_list(self):
        """Returns None for an empty license list regardless of scope."""
        from cc_common.data_model.provider_record_util import ProviderRecordUtility
        from cc_common.data_model.schema.common import LicenseScopeEnum

        self.assertIsNone(
            ProviderRecordUtility.find_most_recently_issued_or_renewed_license([], LicenseScopeEnum.MULTI_STATE)
        )

    def test_find_best_license_complex_scenario(self):
        """With multiple licenses, the one with the most recent issuance is selected regardless of status."""
        from cc_common.data_model.provider_record_util import ProviderRecordUtility
        from cc_common.data_model.schema.common import ActiveInactiveStatus, CompactEligibilityStatus, LicenseScopeEnum

        licenses = [
            {
                **self.base_license,
                'dateOfIssuance': '2024-01-01',
                'dateOfRenewal': '2024-02-25',
                'licenseStatus': ActiveInactiveStatus.ACTIVE,
                'compactEligibility': CompactEligibilityStatus.ELIGIBLE,
            },
            {
                **self.base_license,
                'dateOfIssuance': '2024-02-01',
                'licenseStatus': ActiveInactiveStatus.ACTIVE,
                'compactEligibility': CompactEligibilityStatus.INELIGIBLE,
            },
            {
                **self.base_license,
                'dateOfIssuance': '2024-03-01',
                'licenseStatus': ActiveInactiveStatus.INACTIVE,
                'compactEligibility': CompactEligibilityStatus.INELIGIBLE,
            },
        ]

        best_license = ProviderRecordUtility.find_most_recently_issued_or_renewed_license(
            licenses, LicenseScopeEnum.SINGLE_STATE
        )
        self.assertEqual(best_license['dateOfIssuance'], '2024-03-01')
        self.assertEqual(best_license['compactEligibility'], CompactEligibilityStatus.INELIGIBLE)

    def test_has_paired_single_and_multi_state_license_true_when_matching_pair_exists(self):
        from cc_common.data_model.provider_record_util import ProviderRecordUtility

        licenses = [
            {**self.base_license, 'licenseScope': 'single-state'},
            {**self.base_license, 'licenseScope': 'multi-state', 'licenseNumber': '67890'},
        ]
        self.assertTrue(ProviderRecordUtility.has_paired_single_and_multi_state_license(licenses))

    def test_has_paired_single_and_multi_state_license_false_for_multi_state_only(self):
        from cc_common.data_model.provider_record_util import ProviderRecordUtility

        licenses = [{**self.base_license, 'licenseScope': 'multi-state'}]
        self.assertFalse(ProviderRecordUtility.has_paired_single_and_multi_state_license(licenses))

    def test_has_paired_single_and_multi_state_license_false_for_single_state_only(self):
        from cc_common.data_model.provider_record_util import ProviderRecordUtility

        licenses = [{**self.base_license, 'licenseScope': 'single-state'}]
        self.assertFalse(ProviderRecordUtility.has_paired_single_and_multi_state_license(licenses))

    def test_has_paired_single_and_multi_state_license_false_for_different_jurisdictions(self):
        from cc_common.data_model.provider_record_util import ProviderRecordUtility

        licenses = [
            {**self.base_license, 'licenseScope': 'single-state', 'jurisdiction': 'oh'},
            {**self.base_license, 'licenseScope': 'multi-state', 'jurisdiction': 'ky', 'licenseNumber': '67890'},
        ]
        self.assertFalse(ProviderRecordUtility.has_paired_single_and_multi_state_license(licenses))

    def test_has_paired_single_and_multi_state_license_false_for_different_license_types(self):
        from cc_common.data_model.provider_record_util import ProviderRecordUtility

        licenses = [
            {**self.base_license, 'licenseScope': 'single-state', 'licenseType': 'physician'},
            {
                **self.base_license,
                'licenseScope': 'multi-state',
                'licenseType': 'psychologist',
                'licenseNumber': '67890',
            },
        ]
        self.assertFalse(ProviderRecordUtility.has_paired_single_and_multi_state_license(licenses))

    def test_has_paired_single_and_multi_state_license_ignores_eligibility_and_status(self):
        """Eligibility and active status are not considered when detecting a pairing."""
        from cc_common.data_model.provider_record_util import ProviderRecordUtility
        from cc_common.data_model.schema.common import ActiveInactiveStatus, CompactEligibilityStatus

        licenses = [
            {
                **self.base_license,
                'licenseScope': 'single-state',
                'licenseStatus': ActiveInactiveStatus.INACTIVE,
                'compactEligibility': CompactEligibilityStatus.INELIGIBLE,
            },
            {
                **self.base_license,
                'licenseScope': 'multi-state',
                'licenseNumber': '67890',
                'licenseStatus': ActiveInactiveStatus.INACTIVE,
                'compactEligibility': CompactEligibilityStatus.INELIGIBLE,
            },
        ]
        self.assertTrue(ProviderRecordUtility.has_paired_single_and_multi_state_license(licenses))

    def test_has_paired_single_and_multi_state_license_false_for_empty_list(self):
        from cc_common.data_model.provider_record_util import ProviderRecordUtility

        self.assertFalse(ProviderRecordUtility.has_paired_single_and_multi_state_license([]))

    def test_populate_provider_record_preserves_existing_cuid_across_home_jurisdiction_change(self):
        """An existing publicCompactIdentifier must survive a home-jurisdiction-changing update."""
        from cc_common.data_model.provider_record_util import ProviderRecordUtility
        from common_test.test_data_generator import TestDataGenerator

        current_provider = TestDataGenerator.generate_default_provider(
            {'publicCompactIdentifier': 'SWC-4548-1', 'licenseJurisdiction': 'oh'}
        )
        new_license = TestDataGenerator.generate_default_license({'jurisdiction': 'ky'}).to_dict()

        updated_provider = ProviderRecordUtility.populate_provider_record(current_provider, new_license)

        self.assertEqual('SWC-4548-1', updated_provider.publicCompactIdentifier)
        self.assertEqual('ky', updated_provider.licenseJurisdiction)

    def test_populate_provider_record_sets_new_cuid_when_provided(self):
        from cc_common.data_model.provider_record_util import ProviderRecordUtility
        from common_test.test_data_generator import TestDataGenerator

        new_license = TestDataGenerator.generate_default_license().to_dict()

        updated_provider = ProviderRecordUtility.populate_provider_record(
            None, new_license, public_compact_identifier='SWC-4548-1'
        )

        self.assertEqual('SWC-4548-1', updated_provider.publicCompactIdentifier)

    def test_populate_provider_record_does_not_set_cuid_when_not_provided(self):
        from cc_common.data_model.provider_record_util import ProviderRecordUtility
        from common_test.test_data_generator import TestDataGenerator

        new_license = TestDataGenerator.generate_default_license().to_dict()

        updated_provider = ProviderRecordUtility.populate_provider_record(None, new_license)

        self.assertIsNone(updated_provider.publicCompactIdentifier)

    def test_populate_provider_record_raises_when_overwriting_existing_cuid(self):
        """
        A CUID is write-once, so assigning a new one over an existing one must fail loudly.

        Reaching this state means the caller decided to mint a CUID for a practitioner who already
        had one -- a bug that would otherwise silently replace a published, public-facing identifier.
        """
        from cc_common.data_model.provider_record_util import ProviderRecordUtility
        from cc_common.exceptions import CCInternalException
        from common_test.test_data_generator import TestDataGenerator

        current_provider = TestDataGenerator.generate_default_provider({'publicCompactIdentifier': 'SWC-4548-1'})
        new_license = TestDataGenerator.generate_default_license().to_dict()

        with self.assertRaises(CCInternalException) as context:
            ProviderRecordUtility.populate_provider_record(
                current_provider, new_license, public_compact_identifier='SWC-9999-2'
            )

        self.assertIn('cannot be overwritten', str(context.exception))

    def test_populate_provider_record_allows_existing_cuid_when_no_new_cuid_provided(self):
        """The guard must only fire on an actual overwrite attempt, not on ordinary updates."""
        from cc_common.data_model.provider_record_util import ProviderRecordUtility
        from common_test.test_data_generator import TestDataGenerator

        current_provider = TestDataGenerator.generate_default_provider({'publicCompactIdentifier': 'SWC-4548-1'})
        new_license = TestDataGenerator.generate_default_license().to_dict()

        updated_provider = ProviderRecordUtility.populate_provider_record(current_provider, new_license)

        self.assertEqual('SWC-4548-1', updated_provider.publicCompactIdentifier)

    def test_populate_provider_record_allows_new_cuid_when_none_exists(self):
        """Assigning a CUID to a practitioner who has none is the normal path and must still work."""
        from cc_common.data_model.provider_record_util import ProviderRecordUtility
        from common_test.test_data_generator import TestDataGenerator

        current_provider = TestDataGenerator.generate_default_provider()
        new_license = TestDataGenerator.generate_default_license().to_dict()

        updated_provider = ProviderRecordUtility.populate_provider_record(
            current_provider, new_license, public_compact_identifier='SWC-4548-1'
        )

        self.assertEqual('SWC-4548-1', updated_provider.publicCompactIdentifier)


@patch('cc_common.config._Config.expiration_resolution_date', date(2025, 6, 1))
class TestProviderUserRecordsBestLicense(TstLambdas):
    def _make_provider_records(self, license_overrides_list=None, provider_overrides=None):
        from common_test.test_data_generator import TestDataGenerator

        provider = TestDataGenerator.generate_default_provider(provider_overrides)
        records = [provider.serialize_to_database_record()]
        for overrides in license_overrides_list or []:
            records.append(TestDataGenerator.generate_default_license(overrides).serialize_to_database_record())
        return records

    def _license_fixture_with_mixed_scopes(self):
        from cc_common.data_model.schema.common import LicenseScopeEnum

        lcsw = 'licensed clinical social worker'
        lmsw = 'licensed master social worker'
        return [
            *_license_pair_overrides(
                'oh',
                lcsw,
                single_extra={'dateOfRenewal': date(2026, 1, 1), 'dateOfIssuance': date(2024, 1, 1)},
                multi_extra={'dateOfRenewal': date(2020, 1, 1), 'dateOfIssuance': date(2010, 1, 1)},
            ),
            {
                'jurisdiction': 'oh',
                'licenseType': lmsw,
                'licenseScope': LicenseScopeEnum.SINGLE_STATE,
                'dateOfRenewal': date(2024, 6, 1),
                'dateOfIssuance': date(2020, 1, 1),
            },
        ]

    def test_find_most_recent_licenses_for_each_license_type_filters_by_multi_state_scope(self):
        from cc_common.data_model.provider_record_util import ProviderUserRecords
        from cc_common.data_model.schema.common import LicenseScopeEnum

        provider_user_records = ProviderUserRecords(
            self._make_provider_records(self._license_fixture_with_mixed_scopes())
        )

        licenses = provider_user_records._find_most_recent_licenses_for_each_license_type(LicenseScopeEnum.MULTI_STATE)

        self.assertEqual(1, len(licenses))
        self.assertEqual('multi-state', licenses[0].licenseScope)
        self.assertEqual('licensed clinical social worker', licenses[0].licenseType)
        self.assertEqual('OH-licensed-cli-MS', licenses[0].licenseNumber)

    def test_find_most_recent_licenses_for_each_license_type_filters_by_single_state_scope(self):
        from cc_common.data_model.provider_record_util import ProviderUserRecords
        from cc_common.data_model.schema.common import LicenseScopeEnum

        provider_user_records = ProviderUserRecords(
            self._make_provider_records(self._license_fixture_with_mixed_scopes())
        )

        licenses = provider_user_records._find_most_recent_licenses_for_each_license_type(LicenseScopeEnum.SINGLE_STATE)

        self.assertEqual(2, len(licenses))
        license_types = {lic.licenseType for lic in licenses}
        self.assertEqual({'licensed clinical social worker', 'licensed master social worker'}, license_types)
        lcsw = next(lic for lic in licenses if lic.licenseType == 'licensed clinical social worker')
        self.assertEqual('single-state', lcsw.licenseScope)
        self.assertEqual(date(2026, 1, 1), lcsw.dateOfRenewal)

    def test_find_most_recent_licenses_for_each_license_type_returns_empty_for_unmatched_scope(self):
        from cc_common.data_model.provider_record_util import ProviderUserRecords
        from cc_common.data_model.schema.common import LicenseScopeEnum

        provider_user_records = ProviderUserRecords(
            self._make_provider_records(
                [
                    {
                        'jurisdiction': 'oh',
                        'licenseType': 'licensed clinical social worker',
                        'licenseScope': LicenseScopeEnum.SINGLE_STATE,
                    }
                ]
            )
        )

        self.assertEqual(
            [],
            provider_user_records._find_most_recent_licenses_for_each_license_type(LicenseScopeEnum.MULTI_STATE),
        )

    def test_find_best_license_filters_by_license_type_abbreviation(self):
        from cc_common.data_model.provider_record_util import ProviderUserRecords

        lcsw = 'licensed clinical social worker'
        lmsw = 'licensed master social worker'
        provider_user_records = ProviderUserRecords(
            self._make_provider_records(
                [
                    *_license_pair_overrides(
                        'oh',
                        lcsw,
                        multi_extra={'dateOfRenewal': date(2026, 1, 1)},
                    ),
                    *_license_pair_overrides(
                        'oh',
                        lmsw,
                        multi_extra={'dateOfRenewal': date(2020, 1, 1)},
                    ),
                ]
            )
        )

        best_license = provider_user_records.find_best_license_in_current_known_licenses(
            license_type_abbreviation='lmsw'
        )

        self.assertEqual('lmsw', best_license.licenseTypeAbbreviation)
        self.assertEqual(lmsw, best_license.licenseType)
        self.assertEqual('OH-licensed-mas-MS', best_license.licenseNumber)

    def test_find_best_license_in_current_known_licenses_prefers_multi_state_over_newer_single_state(self):
        from cc_common.data_model.provider_record_util import ProviderUserRecords

        provider_user_records = ProviderUserRecords(
            self._make_provider_records(
                _license_pair_overrides(
                    'oh',
                    'licensed clinical social worker',
                    single_extra={'dateOfRenewal': date(2026, 1, 1)},
                    multi_extra={'dateOfRenewal': date(2020, 1, 1)},
                )
            )
        )

        best_license = provider_user_records.find_best_license_in_current_known_licenses()

        self.assertEqual('multi-state', best_license.licenseScope)
        self.assertEqual('OH-licensed-cli-MS', best_license.licenseNumber)

    def test_find_best_license_in_current_known_licenses_falls_back_to_single_state(self):
        from cc_common.data_model.provider_record_util import ProviderUserRecords
        from cc_common.data_model.schema.common import LicenseScopeEnum

        provider_user_records = ProviderUserRecords(
            self._make_provider_records(
                [
                    {
                        'jurisdiction': 'oh',
                        'licenseType': 'licensed clinical social worker',
                        'licenseScope': LicenseScopeEnum.SINGLE_STATE,
                        'dateOfRenewal': date(2024, 1, 1),
                    }
                ]
            )
        )

        best_license = provider_user_records.find_best_license_in_current_known_licenses()

        self.assertEqual('single-state', best_license.licenseScope)

    def test_find_best_license_raises_when_no_licenses(self):
        from cc_common.data_model.provider_record_util import ProviderUserRecords
        from cc_common.exceptions import CCNotFoundException

        provider_user_records = ProviderUserRecords(self._make_provider_records([]))

        with self.assertRaises(CCNotFoundException):
            provider_user_records.find_best_license_in_current_known_licenses()

    def test_find_best_license_skips_unpaired_multi_state_and_returns_paired_one(self):
        from cc_common.data_model.provider_record_util import ProviderUserRecords
        from cc_common.data_model.schema.common import LicenseScopeEnum

        license_type = 'licensed clinical social worker'
        provider_user_records = ProviderUserRecords(
            self._make_provider_records(
                [
                    {
                        'jurisdiction': 'ky',
                        'licenseType': license_type,
                        'licenseScope': LicenseScopeEnum.MULTI_STATE,
                        'dateOfRenewal': date(2026, 1, 1),
                    },
                    *_license_pair_overrides(
                        'oh',
                        license_type,
                        multi_extra={'dateOfRenewal': date(2020, 1, 1)},
                    ),
                ]
            )
        )

        best_license = provider_user_records.find_best_license_in_current_known_licenses()

        self.assertEqual('multi-state', best_license.licenseScope)
        self.assertEqual('oh', best_license.jurisdiction)
        self.assertEqual('OH-licensed-cli-MS', best_license.licenseNumber)

    def test_find_best_license_returns_home_multi_state_when_no_pair_exists(self):
        from cc_common.data_model.provider_record_util import ProviderUserRecords
        from cc_common.data_model.schema.common import LicenseScopeEnum

        license_type = 'licensed clinical social worker'
        provider_user_records = ProviderUserRecords(
            self._make_provider_records(
                [
                    {
                        'jurisdiction': 'oh',
                        'licenseType': license_type,
                        'licenseScope': LicenseScopeEnum.MULTI_STATE,
                        'dateOfRenewal': date(2024, 1, 1),
                    },
                    {
                        'jurisdiction': 'ky',
                        'licenseType': license_type,
                        'licenseScope': LicenseScopeEnum.MULTI_STATE,
                        'dateOfRenewal': date(2020, 1, 1),
                    },
                ]
            )
        )

        best_license = provider_user_records.find_best_license_in_current_known_licenses()

        self.assertEqual('multi-state', best_license.licenseScope)
        self.assertEqual('oh', best_license.jurisdiction)
        self.assertEqual(date(2024, 1, 1), best_license.dateOfRenewal)

    def test_find_best_license_returns_most_recent_multi_state_outside_home_when_no_home_licenses(self):
        from cc_common.data_model.provider_record_util import ProviderUserRecords
        from cc_common.data_model.schema.common import LicenseScopeEnum

        license_type = 'licensed clinical social worker'
        provider_user_records = ProviderUserRecords(
            self._make_provider_records(
                [
                    {
                        'jurisdiction': 'ky',
                        'licenseType': license_type,
                        'licenseScope': LicenseScopeEnum.MULTI_STATE,
                        'dateOfRenewal': date(2026, 1, 1),
                    },
                    {
                        'jurisdiction': 'co',
                        'licenseType': license_type,
                        'licenseScope': LicenseScopeEnum.MULTI_STATE,
                        'dateOfRenewal': date(2020, 1, 1),
                    },
                ]
            )
        )

        best_license = provider_user_records.find_best_license_in_current_known_licenses()

        self.assertEqual('multi-state', best_license.licenseScope)
        self.assertEqual('ky', best_license.jurisdiction)
        self.assertEqual(date(2026, 1, 1), best_license.dateOfRenewal)

    def test_find_best_license_returns_most_recent_single_state_outside_home_when_no_multi_state(self):
        from cc_common.data_model.provider_record_util import ProviderUserRecords
        from cc_common.data_model.schema.common import LicenseScopeEnum

        license_type = 'licensed clinical social worker'
        provider_user_records = ProviderUserRecords(
            self._make_provider_records(
                [
                    {
                        'jurisdiction': 'ky',
                        'licenseType': license_type,
                        'licenseScope': LicenseScopeEnum.SINGLE_STATE,
                        'dateOfRenewal': date(2024, 1, 1),
                    }
                ]
            )
        )

        best_license = provider_user_records.find_best_license_in_current_known_licenses()

        self.assertEqual('single-state', best_license.licenseScope)
        self.assertEqual('ky', best_license.jurisdiction)


@patch('cc_common.config._Config.expiration_resolution_date', date(2025, 6, 1))
class TestGenerateApiResponseObject(TstLambdas):
    def _make_provider_records(self, provider_overrides=None, license_overrides_list=None, extra_records=None):
        """Build list of provider + license (and optional other) records as dicts for ProviderUserRecords."""
        from common_test.test_data_generator import TestDataGenerator

        if license_overrides_list is None:
            license_overrides_list = []

        provider = TestDataGenerator.generate_default_provider(provider_overrides)
        provider_record = provider.serialize_to_database_record()
        records = [provider_record]
        for overrides in license_overrides_list:
            test_license = TestDataGenerator.generate_default_license(overrides)
            records.append(test_license.serialize_to_database_record())
        if extra_records:
            records.extend(extra_records)
        return records

    def _patch_config_for_privilege_generation(self, live_compact_jurisdictions=None):
        if live_compact_jurisdictions is None:
            live_compact_jurisdictions = {'socw': ['al', 'ky', 'oh']}
        mock_config = MagicMock()
        mock_config.live_compact_jurisdictions = live_compact_jurisdictions
        mock_config.live_compact_jurisdiction_dates = {}
        mock_config.license_type_abbreviations = {
            'socw': {
                'licensed clinical social worker': 'lcsw',
                'licensed master social worker': 'lmsw',
                'licensed bachelors social worker': 'lbsw',
            }
        }
        return patch('cc_common.data_model.provider_record_util.config', mock_config)

    def test_generate_api_response_object_returns_adverse_actions_as_a_top_level_field_for_all_adverse_actions(self):
        # create two adverse_actions, one for a license and one for a privilege, and verify that both are returned in
        # generated api response object
        from cc_common.data_model.provider_record_util import ProviderUserRecords
        from common_test.test_data_generator import TestDataGenerator

        license_adverse_action = TestDataGenerator.generate_default_adverse_action(
            value_overrides={
                'jurisdiction': 'oh',
                'licenseTypeAbbreviation': 'lcsw',
                'licenseType': 'licensed clinical social worker',
                'actionAgainst': 'license',
            }
        )
        privilege_adverse_action = TestDataGenerator.generate_default_adverse_action(
            value_overrides={
                'jurisdiction': 'al',
                'licenseTypeAbbreviation': 'lcsw',
                'licenseType': 'licensed clinical social worker',
                'actionAgainst': 'privilege',
                'effectiveStartDate': date.fromisoformat('2025-05-15'),
            }
        )

        records = self._make_provider_records(
            license_overrides_list=[
                {
                    'jurisdiction': 'oh',
                    'licenseType': 'licensed clinical social worker',
                    'dateOfExpiration': date(2026, 4, 4),
                }
            ],
            extra_records=[
                license_adverse_action.serialize_to_database_record(),
                privilege_adverse_action.serialize_to_database_record(),
            ],
        )
        with self._patch_config_for_privilege_generation():
            provider_user_records = ProviderUserRecords(records)
            api_response = provider_user_records.generate_api_response_object()

        self.assertEqual(
            [license_adverse_action.to_dict(), privilege_adverse_action.to_dict()],
            api_response['adverseActions'],
        )

    def test_generate_api_response_object_public_prefers_multi_state_per_license_type(self):
        from cc_common.data_model.provider_record_util import ProviderUserRecords

        license_type = 'licensed clinical social worker'
        records = self._make_provider_records(
            license_overrides_list=_license_pair_overrides(
                'oh',
                license_type,
                single_extra={'dateOfRenewal': date(2026, 1, 1), 'dateOfIssuance': date(2024, 1, 1)},
                multi_extra={'dateOfRenewal': date(2020, 1, 1), 'dateOfIssuance': date(2010, 1, 1)},
            )
        )
        with self._patch_config_for_privilege_generation():
            provider_user_records = ProviderUserRecords(records)
            api_response = provider_user_records.generate_api_response_object(is_public_response=True)

        self.assertEqual(1, len(api_response['licenses']))
        self.assertEqual('multi-state', api_response['licenses'][0]['licenseScope'])
        self.assertEqual('OH-licensed-cli-MS', api_response['licenses'][0]['licenseNumber'])

    def test_generate_api_response_object_public_raises_when_no_multi_state_licenses(self):
        from cc_common.data_model.provider_record_util import ProviderUserRecords
        from cc_common.data_model.schema.common import LicenseScopeEnum
        from cc_common.exceptions import CCNotFoundException

        records = self._make_provider_records(
            license_overrides_list=[
                {
                    'jurisdiction': 'oh',
                    'licenseType': 'licensed clinical social worker',
                    'licenseScope': LicenseScopeEnum.SINGLE_STATE,
                }
            ]
        )
        with self._patch_config_for_privilege_generation():
            provider_user_records = ProviderUserRecords(records)
            with self.assertRaises(CCNotFoundException):
                provider_user_records.generate_api_response_object(is_public_response=True)

    @patch('cc_common.config._Config.expiration_resolution_date', date(2025, 6, 1))
    def test_generate_api_response_object_marks_multi_state_ineligible_when_single_state_ineligible(self):
        """Displayed multi-state compactEligibility follows the paired single-state license."""
        from cc_common.data_model.provider_record_util import ProviderUserRecords
        from cc_common.data_model.schema.common import CompactEligibilityStatus

        lcsw = 'licensed clinical social worker'
        lmsw = 'licensed master social worker'
        records = self._make_provider_records(
            license_overrides_list=[
                *_license_pair_overrides(
                    'oh',
                    lcsw,
                    single_extra={
                        'jurisdictionUploadedCompactEligibility': CompactEligibilityStatus.INELIGIBLE,
                    },
                ),
                *_license_pair_overrides('al', lmsw),
            ]
        )
        with self._patch_config_for_privilege_generation():
            provider_user_records = ProviderUserRecords(records)
            api_response = provider_user_records.generate_api_response_object()

        eligibility_by_scope = {
            (lic['jurisdiction'], lic['licenseScope']): lic['compactEligibility'] for lic in api_response['licenses']
        }
        self.assertEqual('ineligible', eligibility_by_scope[('oh', 'multi-state')])
        self.assertEqual('ineligible', eligibility_by_scope[('oh', 'single-state')])
        self.assertEqual('eligible', eligibility_by_scope[('al', 'multi-state')])


@patch('cc_common.config._Config.expiration_resolution_date', date(2025, 6, 1))
class TestGenerateOpenSearchDocuments(TstLambdas):
    """Tests for ProviderUserRecords.generate_opensearch_documents()."""

    def _make_provider_records(self, provider_overrides=None, license_overrides_list=None, extra_records=None):
        """Build list of provider + license (and optional other) records as dicts for ProviderUserRecords."""
        from common_test.test_data_generator import TestDataGenerator

        if license_overrides_list is None:
            license_overrides_list = []

        provider = TestDataGenerator.generate_default_provider(provider_overrides)
        provider_record = provider.serialize_to_database_record()
        records = [provider_record]
        for overrides in license_overrides_list:
            test_license = TestDataGenerator.generate_default_license(overrides)
            records.append(test_license.serialize_to_database_record())
        if extra_records:
            records.extend(extra_records)
        return records

    def _patch_config_for_privilege_generation(self, live_compact_jurisdictions=None):
        if live_compact_jurisdictions is None:
            live_compact_jurisdictions = {'socw': ['al', 'ky', 'oh']}
        mock_config = MagicMock()
        mock_config.live_compact_jurisdictions = live_compact_jurisdictions
        mock_config.live_compact_jurisdiction_dates = {}
        mock_config.license_type_abbreviations = {
            'socw': {
                'licensed clinical social worker': 'lcsw',
                'licensed master social worker': 'lmsw',
                'licensed bachelors social worker': 'lbsw',
            }
        }
        return patch('cc_common.data_model.provider_record_util.config', mock_config)

    def test_single_license_pair_returns_two_documents_with_privileges_on_multi_state(self):
        """Provider with single- and multi-state licenses produces two documents; privileges on multi-state only."""
        from cc_common.data_model.provider_record_util import ProviderUserRecords

        license_type = 'licensed clinical social worker'
        records = self._make_provider_records(license_overrides_list=_license_pair_overrides('oh', license_type))
        with self._patch_config_for_privilege_generation():
            provider_user_records = ProviderUserRecords(records)
            docs = provider_user_records.generate_opensearch_documents()

        expected_privileges = [
            _privilege_row(
                privilege_jurisdiction='al',
                license_jurisdiction='oh',
                license_type=license_type,
                date_of_expiration=date(2026, 4, 4),
            ),
            _privilege_row(
                privilege_jurisdiction='ky',
                license_jurisdiction='oh',
                license_type=license_type,
                date_of_expiration=date(2026, 4, 4),
            ),
        ]
        self.assertEqual(
            [
                {
                    'jurisdiction': 'oh',
                    'licenseScope': 'multi-state',
                    'licenseType': license_type,
                    'privileges': expected_privileges,
                },
                {
                    'jurisdiction': 'oh',
                    'licenseScope': 'single-state',
                    'licenseType': license_type,
                    'privileges': [],
                },
            ],
            _opensearch_license_snippets(docs),
        )

    def test_two_licenses_different_types_returns_two_documents(self):
        """Provider with two licenses of different types produces two documents.
        The second license is also ineligible, so its associated privileges should be inactive.
        """
        from cc_common.data_model.provider_record_util import ProviderUserRecords
        from cc_common.data_model.schema.common import CompactEligibilityStatus

        lcsw = 'licensed clinical social worker'
        lmsw = 'licensed master social worker'
        records = self._make_provider_records(
            license_overrides_list=[
                *_license_pair_overrides('al', lcsw),
                *_license_pair_overrides(
                    'oh',
                    lmsw,
                    multi_extra={'jurisdictionUploadedCompactEligibility': CompactEligibilityStatus.INELIGIBLE},
                ),
            ]
        )
        with self._patch_config_for_privilege_generation():
            provider_user_records = ProviderUserRecords(records)
            docs = provider_user_records.generate_opensearch_documents()

        lcsw_privileges = [
            _privilege_row(privilege_jurisdiction='ky', license_jurisdiction='al', license_type=lcsw, status='active'),
            _privilege_row(privilege_jurisdiction='oh', license_jurisdiction='al', license_type=lcsw, status='active'),
        ]
        lmsw_privileges = [
            _privilege_row(
                privilege_jurisdiction='al', license_jurisdiction='oh', license_type=lmsw, status='inactive'
            ),
            _privilege_row(
                privilege_jurisdiction='ky', license_jurisdiction='oh', license_type=lmsw, status='inactive'
            ),
        ]
        self.assertEqual(
            [
                {
                    'jurisdiction': 'al',
                    'licenseScope': 'multi-state',
                    'licenseType': lcsw,
                    'privileges': lcsw_privileges,
                },
                {
                    'jurisdiction': 'al',
                    'licenseScope': 'single-state',
                    'licenseType': lcsw,
                    'privileges': [],
                },
                {
                    'jurisdiction': 'oh',
                    'licenseScope': 'multi-state',
                    'licenseType': lmsw,
                    'privileges': lmsw_privileges,
                },
                {
                    'jurisdiction': 'oh',
                    'licenseScope': 'single-state',
                    'licenseType': lmsw,
                    'privileges': [],
                },
            ],
            _opensearch_license_snippets(docs),
        )

    def test_three_licenses_two_same_type_one_other_sets_most_recent_per_type(self):
        """Two licensed clinical social worker licenses + one licensed master social worker: each type's most recent
        license shows privileges on the multi-state home document."""
        from cc_common.data_model.provider_record_util import ProviderUserRecords
        from cc_common.data_model.schema.common import CompactEligibilityStatus

        lcsw = 'licensed clinical social worker'
        lmsw = 'licensed master social worker'
        records = self._make_provider_records(
            license_overrides_list=[
                {
                    'jurisdiction': 'ky',
                    'licenseType': lcsw,
                    'licenseScope': 'single-state',
                    'licenseNumber': 'KY-COS-OLDER-SS',
                    'dateOfExpiration': date(2026, 4, 4),
                    'dateOfIssuance': date(2005, 1, 1),
                    'dateOfRenewal': date(2010, 6, 1),
                    'compactEligibility': CompactEligibilityStatus.ELIGIBLE,
                    'jurisdictionUploadedCompactEligibility': CompactEligibilityStatus.ELIGIBLE,
                },
                {
                    'jurisdiction': 'ky',
                    'licenseType': lcsw,
                    'licenseScope': 'multi-state',
                    'licenseNumber': 'KY-COS-OLDER-MS',
                    'dateOfExpiration': date(2026, 4, 4),
                    'dateOfIssuance': date(2005, 1, 1),
                    'dateOfRenewal': date(2010, 6, 1),
                    'compactEligibility': CompactEligibilityStatus.ELIGIBLE,
                    'jurisdictionUploadedCompactEligibility': CompactEligibilityStatus.ELIGIBLE,
                },
                *_license_pair_overrides('oh', lcsw),
                *_license_pair_overrides('al', lmsw, multi_extra={'licenseNumber': 'AL-EST-ONLY-MS'}),
            ]
        )
        with self._patch_config_for_privilege_generation():
            provider_user_records = ProviderUserRecords(records)
            docs = provider_user_records.generate_opensearch_documents()

        self.assertEqual(
            [
                {
                    'jurisdiction': 'ky',
                    'licenseScope': 'multi-state',
                    'licenseType': lcsw,
                    'privileges': [],
                },
                {
                    'jurisdiction': 'ky',
                    'licenseScope': 'single-state',
                    'licenseType': lcsw,
                    'privileges': [],
                },
                {
                    'jurisdiction': 'oh',
                    'licenseScope': 'multi-state',
                    'licenseType': lcsw,
                    'privileges': [
                        _privilege_row('al', 'oh', lcsw),
                        _privilege_row('ky', 'oh', lcsw),
                    ],
                },
                {
                    'jurisdiction': 'oh',
                    'licenseScope': 'single-state',
                    'licenseType': lcsw,
                    'privileges': [],
                },
                {
                    'jurisdiction': 'al',
                    'licenseScope': 'multi-state',
                    'licenseType': lmsw,
                    'privileges': [
                        _privilege_row('ky', 'al', lmsw),
                        _privilege_row('oh', 'al', lmsw),
                    ],
                },
                {
                    'jurisdiction': 'al',
                    'licenseScope': 'single-state',
                    'licenseType': lmsw,
                    'privileges': [],
                },
            ],
            _opensearch_license_snippets(docs),
        )

    def test_opensearch_privileges_only_on_multi_state_privilege_home(self):
        """Privileges apply only to the multi-state privilege-home document."""
        from cc_common.data_model.provider_record_util import ProviderUserRecords
        from cc_common.data_model.schema.common import CompactEligibilityStatus, LicenseScopeEnum

        license_type = 'licensed clinical social worker'
        records = self._make_provider_records(
            license_overrides_list=[
                {
                    'jurisdiction': 'al',
                    'licenseType': license_type,
                    'dateOfExpiration': date(2026, 4, 4),
                    'compactEligibility': CompactEligibilityStatus.ELIGIBLE,
                    'licenseScope': LicenseScopeEnum.SINGLE_STATE,
                    'dateOfIssuance': date(2023, 1, 1),
                },
                {
                    'jurisdiction': 'al',
                    'licenseType': license_type,
                    'dateOfExpiration': date(2026, 4, 4),
                    'compactEligibility': CompactEligibilityStatus.ELIGIBLE,
                    'licenseScope': LicenseScopeEnum.MULTI_STATE,
                    'dateOfIssuance': date(2023, 1, 1),
                },
                {
                    'jurisdiction': 'oh',
                    'licenseType': license_type,
                    'dateOfExpiration': date(2026, 4, 4),
                    'licenseScope': LicenseScopeEnum.SINGLE_STATE,
                    'compactEligibility': CompactEligibilityStatus.ELIGIBLE,
                    'dateOfIssuance': date(2024, 6, 1),
                },
                {
                    'jurisdiction': 'oh',
                    'licenseType': license_type,
                    'dateOfExpiration': date(2026, 4, 4),
                    'compactEligibility': CompactEligibilityStatus.ELIGIBLE,
                    'licenseScope': LicenseScopeEnum.MULTI_STATE,
                    # this license was issued more recently, so it should have the privileges associated with it.
                    'dateOfIssuance': date(2024, 6, 1),
                },
            ]
        )
        with self._patch_config_for_privilege_generation():
            provider_user_records = ProviderUserRecords(records)
            docs = provider_user_records.generate_opensearch_documents()

        oh_privileges = [
            _privilege_row('al', 'oh', license_type),
            _privilege_row('ky', 'oh', license_type),
        ]
        self.assertEqual(
            [
                {
                    'jurisdiction': 'al',
                    'licenseScope': 'multi-state',
                    'licenseType': license_type,
                    'privileges': [],
                },
                {
                    'jurisdiction': 'al',
                    'licenseScope': 'single-state',
                    'licenseType': license_type,
                    'privileges': [],
                },
                {
                    'jurisdiction': 'oh',
                    'licenseScope': 'multi-state',
                    'licenseType': license_type,
                    'privileges': oh_privileges,
                },
                {
                    'jurisdiction': 'oh',
                    'licenseScope': 'single-state',
                    'licenseType': license_type,
                    'privileges': [],
                },
            ],
            _opensearch_license_snippets(docs),
        )

    def test_opensearch_includes_privileges_when_single_state_license_exists_but_is_ineligible(self):
        """OpenSearch indexes multi-state home licenses when a single-state license exists in the same
        jurisdiction, even if that single-state license is not compact-eligible."""
        from cc_common.data_model.provider_record_util import ProviderUserRecords
        from cc_common.data_model.schema.common import CompactEligibilityStatus, LicenseScopeEnum

        license_type = 'licensed clinical social worker'
        records = self._make_provider_records(
            license_overrides_list=[
                {
                    'jurisdiction': 'oh',
                    'licenseType': license_type,
                    'dateOfExpiration': date(2026, 4, 4),
                    'licenseScope': LicenseScopeEnum.SINGLE_STATE,
                    'jurisdictionUploadedCompactEligibility': CompactEligibilityStatus.INELIGIBLE,
                    'compactEligibility': CompactEligibilityStatus.INELIGIBLE,
                },
                {
                    'jurisdiction': 'oh',
                    'licenseType': license_type,
                    'dateOfExpiration': date(2026, 4, 4),
                    'licenseScope': LicenseScopeEnum.MULTI_STATE,
                    'compactEligibility': CompactEligibilityStatus.ELIGIBLE,
                    'jurisdictionUploadedCompactEligibility': CompactEligibilityStatus.ELIGIBLE,
                },
            ]
        )
        with self._patch_config_for_privilege_generation():
            provider_user_records = ProviderUserRecords(records)
            docs = provider_user_records.generate_opensearch_documents()

        expected_privileges = [
            _privilege_row('al', 'oh', license_type, status='inactive'),
            _privilege_row('ky', 'oh', license_type, status='inactive'),
        ]
        self.assertEqual(
            [
                {
                    'jurisdiction': 'oh',
                    'licenseScope': 'multi-state',
                    'licenseType': license_type,
                    'privileges': expected_privileges,
                },
                {
                    'jurisdiction': 'oh',
                    'licenseScope': 'single-state',
                    'licenseType': license_type,
                    'privileges': [],
                },
            ],
            _opensearch_license_snippets(docs),
        )

    def test_opensearch_marks_multi_state_ineligible_when_single_state_ineligible(self):
        """OpenSearch multi-state license doc shows ineligible when paired single-state is ineligible."""
        from cc_common.data_model.provider_record_util import ProviderUserRecords
        from cc_common.data_model.schema.common import CompactEligibilityStatus

        lcsw = 'licensed clinical social worker'
        lmsw = 'licensed master social worker'
        records = self._make_provider_records(
            license_overrides_list=[
                *_license_pair_overrides(
                    'oh',
                    lcsw,
                    single_extra={
                        'jurisdictionUploadedCompactEligibility': CompactEligibilityStatus.INELIGIBLE,
                    },
                ),
                *_license_pair_overrides('al', lmsw),
            ]
        )
        with self._patch_config_for_privilege_generation():
            provider_user_records = ProviderUserRecords(records)
            docs = provider_user_records.generate_opensearch_documents()

        eligibility_by_scope = {
            (doc['licenses'][0]['jurisdiction'], doc['licenses'][0]['licenseScope']): doc['licenses'][0][
                'compactEligibility'
            ]
            for doc in docs
        }
        self.assertEqual('ineligible', eligibility_by_scope[('oh', 'multi-state')])
        self.assertEqual('ineligible', eligibility_by_scope[('oh', 'single-state')])
        self.assertEqual('eligible', eligibility_by_scope[('al', 'multi-state')])

    def test_multiple_types_privileges_on_correct_home_licenses(self):
        """Each license type's privileges attach only to that type's multi-state privilege-home document."""
        from cc_common.data_model.provider_record_util import ProviderUserRecords

        lcsw = 'licensed clinical social worker'
        lmsw = 'licensed master social worker'
        records = self._make_provider_records(
            license_overrides_list=[
                *_license_pair_overrides('al', lcsw, single_extra={'dateOfIssuance': date(2023, 1, 1)}),
                *_license_pair_overrides('oh', lmsw, single_extra={'dateOfIssuance': date(2023, 1, 1)}),
            ]
        )
        with self._patch_config_for_privilege_generation():
            provider_user_records = ProviderUserRecords(records)
            docs = provider_user_records.generate_opensearch_documents()

        self.assertEqual(
            [
                {
                    'jurisdiction': 'al',
                    'licenseScope': 'multi-state',
                    'licenseType': lcsw,
                    'privileges': [
                        _privilege_row('ky', 'al', lcsw),
                        _privilege_row('oh', 'al', lcsw),
                    ],
                },
                {
                    'jurisdiction': 'al',
                    'licenseScope': 'single-state',
                    'licenseType': lcsw,
                    'privileges': [],
                },
                {
                    'jurisdiction': 'oh',
                    'licenseScope': 'multi-state',
                    'licenseType': lmsw,
                    'privileges': [
                        _privilege_row('al', 'oh', lmsw),
                        _privilege_row('ky', 'oh', lmsw),
                    ],
                },
                {
                    'jurisdiction': 'oh',
                    'licenseScope': 'single-state',
                    'licenseType': lmsw,
                    'privileges': [],
                },
            ],
            _opensearch_license_snippets(docs),
        )

    def test_license_adverse_actions_included(self):
        """Each document nests license-targeted adverse actions under that license and duplicates them at top level."""
        from cc_common.data_model.provider_record_util import ProviderUserRecords

        license_type = 'licensed clinical social worker'
        records = self._make_provider_records(
            license_overrides_list=_license_pair_overrides('oh', license_type),
            extra_records=[
                self.test_data_generator.generate_default_adverse_action(
                    value_overrides={
                        'jurisdiction': 'oh',
                        'actionAgainst': 'license',
                        'licenseTypeAbbreviation': 'lcsw',
                    }
                ).serialize_to_database_record()
            ],
        )
        with self._patch_config_for_privilege_generation():
            provider_user_records = ProviderUserRecords(records)
            docs = provider_user_records.generate_opensearch_documents()

        license_aa_doc = next(doc for doc in docs if doc['licenses'][0]['licenseScope'] == 'single-state')
        self.assertEqual(
            {
                'licenseAdverseActionCount': 1,
                'topLevelAdverseActionCount': 1,
            },
            {
                'licenseAdverseActionCount': len(license_aa_doc['licenses'][0]['adverseActions']),
                'topLevelAdverseActionCount': len(license_aa_doc['adverseActions']),
            },
        )

    def test_privilege_adverse_actions_included_in_top_level_adverse_actions(self):
        """Privilege-targeted adverse actions are in top-level adverseActions (aggregated list)"""
        from cc_common.data_model.provider_record_util import ProviderUserRecords
        from common_test.test_data_generator import TestDataGenerator

        privilege_aa = TestDataGenerator.generate_default_adverse_action(
            value_overrides={
                'jurisdiction': 'al',
                'licenseTypeAbbreviation': 'lcsw',
                'licenseType': 'licensed clinical social worker',
                'actionAgainst': 'privilege',
                'effectiveStartDate': date(2025, 5, 15),
            }
        )
        license_type = 'licensed clinical social worker'
        records = self._make_provider_records(
            license_overrides_list=_license_pair_overrides('oh', license_type),
            extra_records=[privilege_aa.serialize_to_database_record()],
        )
        with self._patch_config_for_privilege_generation():
            provider_user_records = ProviderUserRecords(records)
            all_aa = provider_user_records.get_adverse_action_records()
            self.assertEqual(
                [{'actionAgainst': 'privilege'}],
                [{'actionAgainst': aa.actionAgainst} for aa in all_aa],
            )
            docs = provider_user_records.generate_opensearch_documents()

        multi_state_doc = next(doc for doc in docs if doc['licenses'][0]['licenseScope'] == 'multi-state')
        self.assertEqual(
            {
                'licenseAdverseActions': [],
                'topLevelAdverseActions': [privilege_aa.to_dict()],
                'privileges': [
                    _privilege_row(
                        'al',
                        'oh',
                        license_type,
                        status='inactive',
                        adverse_actions=[privilege_aa.to_dict()],
                    ),
                    _privilege_row('ky', 'oh', license_type, status='active'),
                ],
            },
            {
                'licenseAdverseActions': multi_state_doc['licenses'][0]['adverseActions'],
                'topLevelAdverseActions': multi_state_doc['adverseActions'],
                'privileges': multi_state_doc['privileges'],
            },
        )

    def test_no_licenses_returns_empty_list(self):
        """Provider with no license records produces an empty list."""
        from cc_common.data_model.provider_record_util import ProviderUserRecords

        records = self._make_provider_records()
        with self._patch_config_for_privilege_generation():
            provider_user_records = ProviderUserRecords(records)
            docs = provider_user_records.generate_opensearch_documents()

        self.assertEqual([], docs)

    def test_opensearch_most_recent_license_for_type_flags_newest_multi_state_per_type(self):
        """Two multi-state licenses of the same type: only the most recent gets mostRecentLicenseForType true."""
        from cc_common.data_model.provider_record_util import ProviderUserRecords
        from cc_common.data_model.schema.common import CompactEligibilityStatus, LicenseScopeEnum

        license_type = 'licensed clinical social worker'
        records = self._make_provider_records(
            license_overrides_list=[
                {
                    'jurisdiction': 'az',
                    'licenseType': license_type,
                    'licenseScope': LicenseScopeEnum.MULTI_STATE,
                    'licenseNumber': 'AZ-OLDER-MS',
                    'dateOfIssuance': date(2010, 1, 1),
                    'dateOfRenewal': date(2015, 1, 1),
                    'compactEligibility': CompactEligibilityStatus.ELIGIBLE,
                    'jurisdictionUploadedCompactEligibility': CompactEligibilityStatus.ELIGIBLE,
                },
                {
                    'jurisdiction': 'oh',
                    'licenseType': license_type,
                    'licenseScope': LicenseScopeEnum.MULTI_STATE,
                    'licenseNumber': 'OH-NEWER-MS',
                    'dateOfIssuance': date(2020, 1, 1),
                    'dateOfRenewal': date(2024, 1, 1),
                    'compactEligibility': CompactEligibilityStatus.ELIGIBLE,
                    'jurisdictionUploadedCompactEligibility': CompactEligibilityStatus.ELIGIBLE,
                },
            ]
        )
        with self._patch_config_for_privilege_generation():
            provider_user_records = ProviderUserRecords(records)
            docs = provider_user_records.generate_opensearch_documents()

        by_jurisdiction = {
            doc['licenses'][0]['jurisdiction']: doc['licenses'][0]['mostRecentLicenseForType'] for doc in docs
        }
        self.assertFalse(by_jurisdiction['az'])
        self.assertTrue(by_jurisdiction['oh'])

    def test_opensearch_single_state_most_recent_license_for_type_always_false(self):
        """Single-state license documents always have mostRecentLicenseForType false, since the
        field is specifically used by multi-state licenses for public search filtering."""
        from cc_common.data_model.provider_record_util import ProviderUserRecords

        license_type = 'licensed clinical social worker'
        records = self._make_provider_records(license_overrides_list=_license_pair_overrides('oh', license_type))
        with self._patch_config_for_privilege_generation():
            provider_user_records = ProviderUserRecords(records)
            docs = provider_user_records.generate_opensearch_documents()

        for doc in docs:
            if doc['licenses'][0]['licenseScope'] == 'single-state':
                self.assertFalse(doc['licenses'][0]['mostRecentLicenseForType'])

    def test_opensearch_most_recent_license_for_type_true_for_each_license_type(self):
        """Each license type's winning multi-state document gets mostRecentLicenseForType true."""
        from cc_common.data_model.provider_record_util import ProviderUserRecords

        lcsw = 'licensed clinical social worker'
        lmsw = 'licensed master social worker'
        records = self._make_provider_records(
            license_overrides_list=[
                *_license_pair_overrides('oh', lcsw),
                *_license_pair_overrides('al', lmsw),
            ]
        )
        with self._patch_config_for_privilege_generation():
            provider_user_records = ProviderUserRecords(records)
            docs = provider_user_records.generate_opensearch_documents()

        multi_state_flags = {
            (doc['licenses'][0]['licenseType'], doc['licenses'][0]['jurisdiction']): doc['licenses'][0][
                'mostRecentLicenseForType'
            ]
            for doc in docs
            if doc['licenses'][0]['licenseScope'] == 'multi-state'
        }
        self.assertTrue(multi_state_flags[(lcsw, 'oh')])
        self.assertTrue(multi_state_flags[(lmsw, 'al')])

    def test_opensearch_documents_include_public_compact_identifier_on_every_document(self):
        """publicCompactIdentifier must be present on every per-license OpenSearch document for the provider."""
        from cc_common.data_model.provider_record_util import ProviderUserRecords

        license_type = 'licensed clinical social worker'
        records = self._make_provider_records(
            provider_overrides={'publicCompactIdentifier': 'SWC-4548-1'},
            license_overrides_list=_license_pair_overrides('oh', license_type),
        )
        with self._patch_config_for_privilege_generation():
            provider_user_records = ProviderUserRecords(records)
            docs = provider_user_records.generate_opensearch_documents()

        self.assertEqual(2, len(docs))
        for doc in docs:
            self.assertEqual('SWC-4548-1', doc['publicCompactIdentifier'])


class TestPopulateProviderRecordAggregateFields(TstLambdas):
    """
    The provider record's encumberedStatus aggregates every license AND privilege the practitioner holds,
    and is maintained by the encumbrance flows. populate_provider_record overlays a single license onto the
    provider record, so it must not carry that field across when refreshing an existing record - otherwise a
    routine license upload (or registration, home-state change, or rollback) silently clears the aggregate.
    """

    def test_existing_provider_keeps_its_own_encumbered_status(self):
        from cc_common.data_model.provider_record_util import ProviderRecordUtility

        # the provider is encumbered because of a privilege, while the license itself was lifted earlier
        # and carries the residual 'unencumbered'
        current_provider = self.test_data_generator.generate_default_provider({'encumberedStatus': 'encumbered'})
        license_record = self.test_data_generator.generate_default_license(
            {'encumberedStatus': 'unencumbered'}
        ).to_dict()

        provider_record = ProviderRecordUtility.populate_provider_record(
            current_provider_record=current_provider,
            license_record=license_record,
        )

        self.assertEqual('encumbered', provider_record.to_dict()['encumberedStatus'])


class TestProviderUserRecordsSsnCorrectionSelectors(TstLambdas):
    """
    Selectors used by the SSN-correction migration to decide which records move with a corrected license.

    A correction is scoped to a single license record - jurisdiction, license type, AND scope - because a
    state may legitimately need to correct only one scope's row, the other having been uploaded under the
    correct SSN all along. The single-state and multi-state licenses of one type must therefore never be
    bundled by these selectors.
    """

    LCSW = 'licensed clinical social worker'
    LMSW = 'licensed master social worker'

    def _records_for_full_practitioner(self):
        """Build a provider holding an LCSW pair in OH, an LMSW single-state in OH, and an LCSW pair in KY."""
        from common_test.test_data_generator import TestDataGenerator

        records = [TestDataGenerator.generate_default_provider().serialize_to_database_record()]

        for overrides in [
            *_license_pair_overrides('oh', self.LCSW),
            *_license_pair_overrides('ky', self.LCSW),
            {'jurisdiction': 'oh', 'licenseType': self.LMSW, 'licenseScope': 'single-state'},
        ]:
            records.append(TestDataGenerator.generate_default_license(overrides).serialize_to_database_record())

        # An adverse action and an investigation against each scope of the OH LCSW license, plus a closed
        # investigation, which must move as well - the migration takes a license's whole history.
        for scope in ('single-state', 'multi-state'):
            records.append(
                TestDataGenerator.generate_default_adverse_action(
                    {
                        'jurisdiction': 'oh',
                        'licenseType': self.LCSW,
                        'licenseTypeAbbreviation': 'lcsw',
                        'licenseScope': scope,
                        'actionAgainst': 'license',
                    }
                ).serialize_to_database_record()
            )
            investigation_overrides = {
                'jurisdiction': 'oh',
                'licenseType': self.LCSW,
                'licenseTypeAbbreviation': 'lcsw',
                'licenseScope': scope,
                'investigationAgainst': 'license',
            }
            # Close the multi-state one, so the fixture covers a closed investigation as well as an open one
            if scope == 'multi-state':
                investigation_overrides['closeDate'] = datetime(2025, 1, 1, tzinfo=UTC)
            records.append(
                TestDataGenerator.generate_default_investigation(investigation_overrides).serialize_to_database_record()
            )
            records.append(
                TestDataGenerator.generate_default_license_update(
                    {'jurisdiction': 'oh', 'licenseType': self.LCSW, 'licenseScope': scope}
                ).serialize_to_database_record()
            )

        # An adverse action on the KY license, which must NOT move when OH is corrected
        records.append(
            TestDataGenerator.generate_default_adverse_action(
                {
                    'jurisdiction': 'ky',
                    'licenseType': self.LCSW,
                    'licenseTypeAbbreviation': 'lcsw',
                    'licenseScope': 'single-state',
                    'actionAgainst': 'license',
                }
            ).serialize_to_database_record()
        )

        records.append(TestDataGenerator.generate_default_provider_update().serialize_to_database_record())
        return records

    def test_returns_only_the_requested_scope(self):
        from cc_common.data_model.provider_record_util import ProviderUserRecords

        records = ProviderUserRecords(self._records_for_full_practitioner())

        associated = records.get_records_associated_with_license('oh', self.LCSW, 'single-state')

        licenses = [record for record in associated if record.type == 'license']
        self.assertEqual(1, len(licenses))
        self.assertEqual('single-state', licenses[0].licenseScope)
        for record in associated:
            self.assertEqual(
                'single-state',
                record.licenseScope,
                'the multi-state row may have been uploaded under the correct SSN all along, so nothing '
                'of the other scope may be selected',
            )

    def test_returns_dependent_records_for_the_selected_license(self):
        """The closed multi-state investigation in the fixture proves closed history moves too."""
        from cc_common.data_model.provider_record_util import ProviderUserRecords

        records = ProviderUserRecords(self._records_for_full_practitioner())

        counts_by_scope = {}
        for scope in ('single-state', 'multi-state'):
            counts = {}
            for record in records.get_records_associated_with_license('oh', self.LCSW, scope):
                counts[record.type] = counts.get(record.type, 0) + 1
            counts_by_scope[scope] = counts

        expected = {'license': 1, 'adverseAction': 1, 'investigation': 1, 'licenseUpdate': 1}
        self.assertEqual(
            {'single-state': expected, 'multi-state': expected},
            counts_by_scope,
            'each scope selects its own license, adverse actions, investigations (including closed) and '
            'update history, and nothing of its mate',
        )

    def test_excludes_records_for_other_jurisdictions_and_license_types(self):
        from cc_common.data_model.provider_record_util import ProviderUserRecords

        records = ProviderUserRecords(self._records_for_full_practitioner())

        associated = records.get_records_associated_with_license('oh', self.LCSW, 'single-state')

        for record in associated:
            self.assertEqual('oh', record.jurisdiction)
            self.assertEqual(self.LCSW, record.licenseType)

    def test_returns_empty_when_no_license_matches(self):
        from cc_common.data_model.provider_record_util import ProviderUserRecords

        records = ProviderUserRecords(self._records_for_full_practitioner())

        # wrong jurisdiction, wrong license type, and a scope the provider holds no license for
        self.assertEqual([], records.get_records_associated_with_license('ne', self.LCSW, 'single-state'))
        self.assertEqual(
            [], records.get_records_associated_with_license('oh', 'licensed social worker', 'single-state')
        )
        self.assertEqual([], records.get_records_associated_with_license('oh', self.LMSW, 'multi-state'))


class TestHomeJurisdictionForLicenseType(TstLambdas):
    """
    Resolving the home jurisdiction a privilege is generated from, which is what an adverse action or
    investigation records at creation so an SSN correction can later route it.
    """

    LCSW = 'licensed clinical social worker'
    LMSW = 'licensed master social worker'

    def _records(self, license_overrides, provider_overrides=None):
        from cc_common.data_model.provider_record_util import ProviderUserRecords
        from common_test.test_data_generator import TestDataGenerator

        provider = TestDataGenerator.generate_default_provider(provider_overrides)
        records = [provider.serialize_to_database_record()]
        for overrides in license_overrides:
            records.append(TestDataGenerator.generate_default_license(overrides).serialize_to_database_record())
        return ProviderUserRecords(records)

    def test_returns_the_jurisdiction_of_the_paired_multi_state_license(self):
        records = self._records(_license_pair_overrides('ky', self.LCSW))

        self.assertEqual('ky', records.get_home_jurisdiction_for_license_type(self.LCSW))

    def test_resolves_per_license_type_not_per_provider(self):
        """
        The decisive case. A practitioner can hold a home license in one state for one license type and
        another state for a different type, while the provider record carries a single licenseJurisdiction.
        Resolving from the provider record would stamp the wrong jurisdiction on one of the two.
        """
        records = self._records(
            [
                *_license_pair_overrides('oh', self.LCSW),
                *_license_pair_overrides('ky', self.LMSW),
            ],
            provider_overrides={'licenseJurisdiction': 'oh'},
        )

        self.assertEqual('oh', records.get_home_jurisdiction_for_license_type(self.LCSW))
        self.assertEqual('ky', records.get_home_jurisdiction_for_license_type(self.LMSW))

    def test_returns_none_when_the_license_type_has_no_paired_multi_state_license(self):
        """An unpaired license generates no privileges, so it has no home jurisdiction to speak of."""
        from cc_common.data_model.schema.common import LicenseScopeEnum

        records = self._records(
            [{'jurisdiction': 'oh', 'licenseType': self.LCSW, 'licenseScope': LicenseScopeEnum.SINGLE_STATE}]
        )

        self.assertIsNone(records.get_home_jurisdiction_for_license_type(self.LCSW))

    def test_prefers_the_most_recently_renewed_paired_multi_state_license(self):
        """Matches how generate_privileges_for_provider picks the home license."""
        records = self._records(
            [
                *_license_pair_overrides('oh', self.LCSW, multi_extra={'dateOfRenewal': date(2020, 1, 1)}),
                *_license_pair_overrides('ky', self.LCSW, multi_extra={'dateOfRenewal': date(2024, 1, 1)}),
            ]
        )

        self.assertEqual('ky', records.get_home_jurisdiction_for_license_type(self.LCSW))


class TestGetAllRecordsExceptTheProviderRecord(TstLambdas):
    """
    The full-migration selector, which must move an entire provider partition.

    A full migration deletes the old top-level provider record, so anything this returns short of 'the
    whole partition' is a record orphaned under a provider that no longer exists. That makes 'everything
    except the provider record' the contract, rather than 'everything the migration happens to know about'.
    """

    def _records_covering_every_type(self):
        """One record of every type this system stores in a provider partition."""
        from common_test.test_data_generator import TestDataGenerator

        return [
            TestDataGenerator.generate_default_provider().serialize_to_database_record(),
            TestDataGenerator.generate_default_provider_update().serialize_to_database_record(),
            TestDataGenerator.generate_default_license().serialize_to_database_record(),
            TestDataGenerator.generate_default_license_update().serialize_to_database_record(),
            TestDataGenerator.generate_default_adverse_action().serialize_to_database_record(),
            TestDataGenerator.generate_default_investigation().serialize_to_database_record(),
        ]

    def test_returns_every_record_but_the_provider_record(self):
        from cc_common.data_model.provider_record_util import ProviderRecordType, ProviderUserRecords

        records = ProviderUserRecords(self._records_covering_every_type())

        returned = records.get_all_records_except_the_provider_record()

        self.assertEqual(5, len(returned))
        self.assertNotIn(ProviderRecordType.PROVIDER, [record.type for record in returned])

    def test_covers_every_record_type_the_system_defines(self):
        """
        Guards the failure mode this selector exists to prevent.

        A record type added to ProviderRecordType but not handled by ProviderUserRecords is dropped at
        construction with only a logged warning. In a full migration that record would be left behind in a
        partition whose provider record has been deleted, so this asserts the two stay in step.
        """
        from cc_common.data_model.provider_record_util import ProviderRecordType, ProviderUserRecords

        records = ProviderUserRecords(self._records_covering_every_type())

        returned_types = {record.type for record in records.get_all_records_except_the_provider_record()}

        expected_types = {
            record_type for record_type in ProviderRecordType if record_type != ProviderRecordType.PROVIDER
        }
        self.assertEqual(expected_types, returned_types)


def _history_value(value):
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return value


ISSUANCE_AT = datetime.fromisoformat('2021-03-15T00:00:00+00:00')
HOME_CHANGE_AT = datetime.fromisoformat('2022-06-01T14:32:00+00:00')
RENEWAL_AT = datetime.fromisoformat('2023-03-15T00:00:00+00:00')
ENCUMBRANCE_ON = date(2022, 9, 10)
ENCUMBRANCE_RECORDED_AT = datetime.fromisoformat('2022-09-10T18:45:00+00:00')
LIFT_ON = date(2023, 1, 5)
PRIVILEGE_ENCUMBRANCE_ON = date(2023, 5, 20)
NPDB_CATEGORIES = [
    'Substandard Care or Patient Neglect/Abuse',
    'Fraud, Deception, or Misrepresentation',
]
ENCUMBRANCE_TYPE = 'required supervision'
LICENSE_TYPE = 'licensed clinical social worker'


class TestConstructHistory(TstLambdas):
    """History assembly for licenses and privileges. These fail until the methods exist."""

    def setUp(self):
        super().setUp()
        from cc_common.data_model import provider_record_util

        # Set the cache directly so reading it does not load compact configuration.
        self._history_config = provider_record_util.config
        self._had_live_dates = 'live_compact_jurisdiction_dates' in self._history_config.__dict__
        self._previous_live_dates = self._history_config.__dict__.get('live_compact_jurisdiction_dates')
        self._history_config.__dict__['live_compact_jurisdiction_dates'] = {'socw': {}}

    def tearDown(self):
        if self._had_live_dates:
            self._history_config.__dict__['live_compact_jurisdiction_dates'] = self._previous_live_dates
        else:
            self._history_config.__dict__.pop('live_compact_jurisdiction_dates', None)
        super().tearDown()

    def _set_jurisdiction_live_dates(self, dates_by_jurisdiction: dict[str, datetime]) -> None:
        self._history_config.__dict__['live_compact_jurisdiction_dates'] = {'socw': dates_by_jurisdiction}

    def _loaded(self, *objects):
        from cc_common.data_model.provider_record_util import ProviderUserRecords

        return ProviderUserRecords([obj.serialize_to_database_record() for obj in objects])

    def _license(
        self,
        *,
        scope='multi-state',
        first_upload_date=ISSUANCE_AT,
        license_type=LICENSE_TYPE,
        license_number=None,
    ):
        return self.test_data_generator.generate_default_license(
            {
                'licenseScope': scope,
                'jurisdiction': 'oh',
                'licenseType': license_type,
                'firstUploadDate': first_upload_date,
                'licenseNumber': license_number or f'history-{scope}',
            }
        )

    def _renewal(self, *, scope='multi-state'):
        return self.test_data_generator.generate_default_license_update(
            {
                'updateType': 'renewal',
                'licenseScope': scope,
                'jurisdiction': 'oh',
                'licenseType': LICENSE_TYPE,
                'effectiveDate': RENEWAL_AT,
                'createDate': RENEWAL_AT,
            }
        )

    def _home_jurisdiction_change(self):
        previous = self.test_data_generator.generate_default_provider({'licenseJurisdiction': 'az'})
        return self.test_data_generator.generate_default_provider_update(
            {
                'updateType': 'homeJurisdictionChange',
                'createDate': HOME_CHANGE_AT,
                'previous': previous.to_dict(),
                'updatedValues': {'licenseJurisdiction': 'oh'},
            }
        )

    def _adverse_action(
        self,
        *,
        action_against,
        jurisdiction,
        license_scope,
        start,
        adverse_action_id,
        lift_on=None,
        recorded_at=ENCUMBRANCE_RECORDED_AT,
    ):
        overrides = {
            'actionAgainst': action_against,
            'jurisdiction': jurisdiction,
            'licenseScope': license_scope,
            'licenseType': LICENSE_TYPE,
            'licenseTypeAbbreviation': 'lcsw',
            'effectiveStartDate': start,
            'creationDate': recorded_at,
            'encumbranceType': ENCUMBRANCE_TYPE,
            'clinicalPrivilegeActionCategories': NPDB_CATEGORIES,
            'adverseActionId': adverse_action_id,
        }
        if lift_on is not None:
            overrides['effectiveLiftDate'] = lift_on
        return self.test_data_generator.generate_default_adverse_action(overrides)

    def _privilege(self, jurisdiction, license_type=LICENSE_TYPE):
        return {
            'type': 'privilege',
            'jurisdiction': jurisdiction,
            'licenseType': license_type,
            'licenseJurisdiction': 'oh',
        }

    def _license_record(self, provider_records, scope):
        return next(record for record in provider_records.get_license_records() if record.licenseScope == scope)

    def _by_type(self, history):
        grouped = {}
        for event in history:
            grouped.setdefault(event['updateType'], []).append(event)
        return grouped

    def _assert_staff_fields_absent(self, event):
        self.assertNotIn('npdbCategories', event)
        self.assertNotIn('encumbranceType', event)

    def test_license_history_issuance_only(self):
        provider = self.test_data_generator.generate_default_provider()
        license_data = self._license()
        provider_records = self._loaded(provider, license_data)

        history = provider_records.construct_license_history(
            self._license_record(provider_records, 'multi-state'),
            should_include_encumbrance_details=False,
        )

        self.assertEqual(['issuance'], [event['updateType'] for event in history])
        issuance = history[0]
        self.assertEqual('2021-03-15T00:00:00+00:00', _history_value(issuance['effectiveDate']))
        self.assertEqual('2021-03-15T00:00:00+00:00', _history_value(issuance['createDate']))

    def test_license_history_renewal_event(self):
        provider = self.test_data_generator.generate_default_provider()
        license_data = self._license()
        provider_records = self._loaded(provider, license_data, self._renewal())

        history = provider_records.construct_license_history(
            self._license_record(provider_records, 'multi-state'),
            should_include_encumbrance_details=False,
        )
        renewal = self._by_type(history)['renewal'][0]
        self.assertEqual('2023-03-15T00:00:00+00:00', _history_value(renewal['effectiveDate']))
        self.assertEqual('2023-03-15T00:00:00+00:00', _history_value(renewal['createDate']))

    def test_license_history_encumbrance_event_public(self):
        provider = self.test_data_generator.generate_default_provider()
        license_data = self._license()
        adverse_action = self._adverse_action(
            action_against='license',
            jurisdiction='oh',
            license_scope='multi-state',
            start=ENCUMBRANCE_ON,
            adverse_action_id='11111111-1111-1111-1111-111111111111',
        )
        provider_records = self._loaded(provider, license_data, adverse_action)

        history = provider_records.construct_license_history(
            self._license_record(provider_records, 'multi-state'),
            should_include_encumbrance_details=False,
        )
        encumbrance = self._by_type(history)['encumbrance'][0]
        self.assertEqual('2022-09-10', _history_value(encumbrance['effectiveDate']))
        self.assertEqual('2022-09-10T18:45:00+00:00', _history_value(encumbrance['createDate']))
        self.assertNotIn('liftingEncumbrance', self._by_type(history))
        self._assert_staff_fields_absent(encumbrance)

    def test_license_history_encumbrance_event_staff(self):
        provider = self.test_data_generator.generate_default_provider()
        license_data = self._license()
        adverse_action = self._adverse_action(
            action_against='license',
            jurisdiction='oh',
            license_scope='multi-state',
            start=ENCUMBRANCE_ON,
            adverse_action_id='11111111-1111-1111-1111-111111111111',
        )
        provider_records = self._loaded(provider, license_data, adverse_action)

        history = provider_records.construct_license_history(
            self._license_record(provider_records, 'multi-state'),
            should_include_encumbrance_details=True,
        )
        encumbrance = self._by_type(history)['encumbrance'][0]
        self.assertEqual(NPDB_CATEGORIES, encumbrance['npdbCategories'])
        self.assertEqual(ENCUMBRANCE_TYPE, encumbrance['encumbranceType'])

    def test_license_history_lifting_encumbrance_event(self):
        provider = self.test_data_generator.generate_default_provider()
        license_data = self._license()
        adverse_action = self._adverse_action(
            action_against='license',
            jurisdiction='oh',
            license_scope='multi-state',
            start=ENCUMBRANCE_ON,
            lift_on=LIFT_ON,
            adverse_action_id='11111111-1111-1111-1111-111111111111',
        )
        provider_records = self._loaded(provider, license_data, adverse_action)

        history = provider_records.construct_license_history(
            self._license_record(provider_records, 'multi-state'),
            should_include_encumbrance_details=False,
        )
        by_type = self._by_type(history)
        self.assertEqual('2022-09-10', _history_value(by_type['encumbrance'][0]['effectiveDate']))
        lifting = by_type['liftingEncumbrance'][0]
        self.assertEqual('2023-01-05', _history_value(lifting['effectiveDate']))
        self.assertEqual('2022-09-10T18:45:00+00:00', _history_value(lifting['createDate']))

    def test_license_history_home_jurisdiction_change_on_multi_state_license(self):
        provider = self.test_data_generator.generate_default_provider()
        license_data = self._license()
        provider_records = self._loaded(provider, license_data, self._home_jurisdiction_change())

        history = provider_records.construct_license_history(
            self._license_record(provider_records, 'multi-state'),
            should_include_encumbrance_details=False,
        )
        change = self._by_type(history)['homeJurisdictionChange'][0]
        self.assertEqual('2022-06-01T14:32:00+00:00', _history_value(change['effectiveDate']))
        self.assertEqual('2022-06-01T14:32:00+00:00', _history_value(change['createDate']))
        self.assertEqual('az', change['previousHomeJurisdiction'])
        self.assertEqual('oh', change['newHomeJurisdiction'])

    def test_license_history_home_jurisdiction_change_not_on_single_state_license(self):
        provider = self.test_data_generator.generate_default_provider()
        license_data = self._license(scope='single-state')
        provider_records = self._loaded(provider, license_data, self._home_jurisdiction_change())

        history = provider_records.construct_license_history(
            self._license_record(provider_records, 'single-state'),
            should_include_encumbrance_details=False,
        )
        self.assertNotIn('homeJurisdictionChange', self._by_type(history))

    def test_license_history_events_sorted_by_effective_date(self):
        provider = self.test_data_generator.generate_default_provider()
        license_data = self._license()
        # Insert later events first so sort order is not insertion order.
        provider_records = self._loaded(
            provider,
            license_data,
            self._renewal(),
            self._adverse_action(
                action_against='license',
                jurisdiction='oh',
                license_scope='multi-state',
                start=ENCUMBRANCE_ON,
                lift_on=LIFT_ON,
                adverse_action_id='11111111-1111-1111-1111-111111111111',
            ),
            self._home_jurisdiction_change(),
        )

        history = provider_records.construct_license_history(
            self._license_record(provider_records, 'multi-state'),
            should_include_encumbrance_details=False,
        )
        self.assertEqual(
            ['issuance', 'homeJurisdictionChange', 'encumbrance', 'liftingEncumbrance', 'renewal'],
            [event['updateType'] for event in history],
        )

    def test_license_history_multiple_event_types_combined(self):
        provider = self.test_data_generator.generate_default_provider()
        license_data = self._license()
        provider_records = self._loaded(
            provider,
            license_data,
            self._renewal(),
            self._adverse_action(
                action_against='license',
                jurisdiction='oh',
                license_scope='multi-state',
                start=ENCUMBRANCE_ON,
                adverse_action_id='11111111-1111-1111-1111-111111111111',
            ),
            self._home_jurisdiction_change(),
        )

        history = provider_records.construct_license_history(
            self._license_record(provider_records, 'multi-state'),
            should_include_encumbrance_details=True,
        )
        by_type = self._by_type(history)
        self.assertEqual({'issuance', 'renewal', 'encumbrance', 'homeJurisdictionChange'}, set(by_type))
        self.assertEqual('az', by_type['homeJurisdictionChange'][0]['previousHomeJurisdiction'])
        self.assertEqual('oh', by_type['homeJurisdictionChange'][0]['newHomeJurisdiction'])
        self.assertEqual(NPDB_CATEGORIES, by_type['encumbrance'][0]['npdbCategories'])

    def test_privilege_history_issuance_only(self):
        provider = self.test_data_generator.generate_default_provider()
        license_data = self._license()
        provider_records = self._loaded(provider, license_data)

        history = provider_records.construct_privilege_history(
            self._privilege('ne'),
            should_include_encumbrance_details=False,
        )
        self.assertEqual(['issuance'], [event['updateType'] for event in history])
        self.assertEqual('2021-03-15T00:00:00+00:00', _history_value(history[0]['effectiveDate']))
        self.assertEqual('2021-03-15T00:00:00+00:00', _history_value(history[0]['createDate']))

    def test_privilege_history_issuance_uses_upload_date_for_that_license_type(self):
        """An earlier multi-state license of another type must not set this privilege's issuance date."""
        lmsw = 'licensed master social worker'
        lmsw_uploaded_at = datetime.fromisoformat('2024-07-01T00:00:00+00:00')
        provider = self.test_data_generator.generate_default_provider()
        provider_records = self._loaded(
            provider,
            self._license(),
            self._license(
                license_type=lmsw,
                first_upload_date=lmsw_uploaded_at,
                license_number='history-lmsw-multi',
            ),
            # An earlier single-state license of the same type is not a privilege issuance.
            self._license(
                scope='single-state',
                license_type=lmsw,
                first_upload_date=datetime.fromisoformat('2020-01-01T00:00:00+00:00'),
                license_number='history-lmsw-single',
            ),
        )

        lcsw_history = provider_records.construct_privilege_history(
            self._privilege('ne'),
            should_include_encumbrance_details=False,
        )
        lmsw_history = provider_records.construct_privilege_history(
            self._privilege('ne', license_type=lmsw),
            should_include_encumbrance_details=False,
        )

        lcsw_issuance = self._by_type(lcsw_history)['issuance'][0]
        lmsw_issuance = self._by_type(lmsw_history)['issuance'][0]
        self.assertEqual('2021-03-15T00:00:00+00:00', _history_value(lcsw_issuance['effectiveDate']))
        self.assertEqual('2021-03-15T00:00:00+00:00', _history_value(lcsw_issuance['createDate']))
        self.assertEqual('2024-07-01T00:00:00+00:00', _history_value(lmsw_issuance['effectiveDate']))
        self.assertEqual('2024-07-01T00:00:00+00:00', _history_value(lmsw_issuance['createDate']))

    def test_privilege_history_issuance_is_live_date_when_jurisdiction_went_live_after_upload(self):
        """The privilege does not exist until the jurisdiction is live."""
        live_at = datetime.fromisoformat('2023-04-01T00:00:00+00:00')
        self._set_jurisdiction_live_dates({'ne': live_at})
        provider = self.test_data_generator.generate_default_provider()
        provider_records = self._loaded(provider, self._license())

        history = provider_records.construct_privilege_history(
            self._privilege('ne'),
            should_include_encumbrance_details=False,
        )

        issuance = self._by_type(history)['issuance'][0]
        self.assertEqual('2023-04-01T00:00:00+00:00', _history_value(issuance['effectiveDate']))
        self.assertEqual('2023-04-01T00:00:00+00:00', _history_value(issuance['createDate']))

    def test_privilege_history_issuance_is_upload_date_when_license_uploaded_after_jurisdiction_went_live(self):
        """A license uploaded after the jurisdiction is live is issued on the upload date."""
        self._set_jurisdiction_live_dates({'ne': datetime.fromisoformat('2020-01-01T00:00:00+00:00')})
        provider = self.test_data_generator.generate_default_provider()
        provider_records = self._loaded(provider, self._license())

        history = provider_records.construct_privilege_history(
            self._privilege('ne'),
            should_include_encumbrance_details=False,
        )

        issuance = self._by_type(history)['issuance'][0]
        self.assertEqual('2021-03-15T00:00:00+00:00', _history_value(issuance['effectiveDate']))
        self.assertEqual('2021-03-15T00:00:00+00:00', _history_value(issuance['createDate']))

    def test_privilege_history_issuance_uses_each_jurisdiction_live_date(self):
        """Each privilege uses its own jurisdiction's go-live time, or the upload date when none was recorded."""
        self._set_jurisdiction_live_dates(
            {
                'ne': datetime.fromisoformat('2022-08-01T00:00:00+00:00'),
                'al': datetime.fromisoformat('2019-01-01T00:00:00+00:00'),
            }
        )
        provider = self.test_data_generator.generate_default_provider()
        provider_records = self._loaded(provider, self._license())

        histories = {
            jurisdiction: provider_records.construct_privilege_history(
                self._privilege(jurisdiction),
                should_include_encumbrance_details=False,
            )
            for jurisdiction in ('ne', 'al', 'tx')
        }
        self.assertEqual(
            '2022-08-01T00:00:00+00:00',
            _history_value(self._by_type(histories['ne'])['issuance'][0]['effectiveDate']),
        )
        self.assertEqual(
            '2021-03-15T00:00:00+00:00',
            _history_value(self._by_type(histories['al'])['issuance'][0]['effectiveDate']),
        )
        self.assertEqual(
            '2021-03-15T00:00:00+00:00',
            _history_value(self._by_type(histories['tx'])['issuance'][0]['effectiveDate']),
        )

    def test_privilege_history_issuance_compares_each_license_type_upload_to_the_jurisdiction_live_date(self):
        """One jurisdiction's go-live time is compared separately with each license type's upload date."""
        lmsw = 'licensed master social worker'
        self._set_jurisdiction_live_dates({'ne': datetime.fromisoformat('2023-01-01T00:00:00+00:00')})
        provider = self.test_data_generator.generate_default_provider()
        provider_records = self._loaded(
            provider,
            self._license(),
            self._license(
                license_type=lmsw,
                first_upload_date=datetime.fromisoformat('2024-07-01T00:00:00+00:00'),
                license_number='history-lmsw-multi',
            ),
            self._license(
                scope='single-state',
                license_type=lmsw,
                first_upload_date=datetime.fromisoformat('2020-01-01T00:00:00+00:00'),
                license_number='history-lmsw-single',
            ),
        )

        lcsw_history = provider_records.construct_privilege_history(
            self._privilege('ne'),
            should_include_encumbrance_details=False,
        )
        lmsw_history = provider_records.construct_privilege_history(
            self._privilege('ne', license_type=lmsw),
            should_include_encumbrance_details=False,
        )

        self.assertEqual(
            '2023-01-01T00:00:00+00:00',
            _history_value(self._by_type(lcsw_history)['issuance'][0]['effectiveDate']),
        )
        self.assertEqual(
            '2024-07-01T00:00:00+00:00',
            _history_value(self._by_type(lmsw_history)['issuance'][0]['effectiveDate']),
        )

    def test_privilege_history_encumbrance_event_public(self):
        provider = self.test_data_generator.generate_default_provider()
        license_data = self._license()
        adverse_action = self._adverse_action(
            action_against='privilege',
            jurisdiction='ne',
            license_scope='single-state',
            start=PRIVILEGE_ENCUMBRANCE_ON,
            adverse_action_id='22222222-2222-2222-2222-222222222222',
            recorded_at=datetime.fromisoformat('2023-05-20T11:00:00+00:00'),
        )
        provider_records = self._loaded(provider, license_data, adverse_action)

        history = provider_records.construct_privilege_history(
            self._privilege('ne'),
            should_include_encumbrance_details=False,
        )
        encumbrance = self._by_type(history)['encumbrance'][0]
        self.assertEqual('2023-05-20', _history_value(encumbrance['effectiveDate']))
        self.assertEqual('2023-05-20T11:00:00+00:00', _history_value(encumbrance['createDate']))
        self._assert_staff_fields_absent(encumbrance)

    def test_privilege_history_encumbrance_event_staff(self):
        provider = self.test_data_generator.generate_default_provider()
        license_data = self._license()
        adverse_action = self._adverse_action(
            action_against='privilege',
            jurisdiction='ne',
            license_scope='single-state',
            start=PRIVILEGE_ENCUMBRANCE_ON,
            adverse_action_id='22222222-2222-2222-2222-222222222222',
            recorded_at=datetime.fromisoformat('2023-05-20T11:00:00+00:00'),
        )
        provider_records = self._loaded(provider, license_data, adverse_action)

        history = provider_records.construct_privilege_history(
            self._privilege('ne'),
            should_include_encumbrance_details=True,
        )
        encumbrance = self._by_type(history)['encumbrance'][0]
        self.assertEqual(NPDB_CATEGORIES, encumbrance['npdbCategories'])
        self.assertEqual(ENCUMBRANCE_TYPE, encumbrance['encumbranceType'])

    def test_privilege_history_lifting_encumbrance_event(self):
        provider = self.test_data_generator.generate_default_provider()
        license_data = self._license()
        adverse_action = self._adverse_action(
            action_against='privilege',
            jurisdiction='ne',
            license_scope='single-state',
            start=PRIVILEGE_ENCUMBRANCE_ON,
            lift_on=date(2024, 1, 1),
            adverse_action_id='22222222-2222-2222-2222-222222222222',
            recorded_at=datetime.fromisoformat('2023-05-20T11:00:00+00:00'),
        )
        provider_records = self._loaded(provider, license_data, adverse_action)

        history = provider_records.construct_privilege_history(
            self._privilege('ne'),
            should_include_encumbrance_details=False,
        )
        by_type = self._by_type(history)
        self.assertIn('encumbrance', by_type)
        lifting = by_type['liftingEncumbrance'][0]
        self.assertEqual('2024-01-01', _history_value(lifting['effectiveDate']))
        self.assertEqual('2023-05-20T11:00:00+00:00', _history_value(lifting['createDate']))

    def test_privilege_history_home_jurisdiction_change(self):
        provider = self.test_data_generator.generate_default_provider()
        license_data = self._license()
        provider_records = self._loaded(provider, license_data, self._home_jurisdiction_change())

        history = provider_records.construct_privilege_history(
            self._privilege('ne'),
            should_include_encumbrance_details=False,
        )
        change = self._by_type(history)['homeJurisdictionChange'][0]
        self.assertEqual('2022-06-01T14:32:00+00:00', _history_value(change['effectiveDate']))
        self.assertEqual('az', change['previousHomeJurisdiction'])
        self.assertEqual('oh', change['newHomeJurisdiction'])

    def test_privilege_history_events_sorted_by_effective_date(self):
        provider = self.test_data_generator.generate_default_provider()
        license_data = self._license()
        adverse_action = self._adverse_action(
            action_against='privilege',
            jurisdiction='ne',
            license_scope='single-state',
            start=PRIVILEGE_ENCUMBRANCE_ON,
            lift_on=date(2024, 1, 1),
            adverse_action_id='22222222-2222-2222-2222-222222222222',
            recorded_at=datetime.fromisoformat('2023-05-20T11:00:00+00:00'),
        )
        provider_records = self._loaded(provider, license_data, adverse_action, self._home_jurisdiction_change())

        history = provider_records.construct_privilege_history(
            self._privilege('ne'),
            should_include_encumbrance_details=False,
        )
        self.assertEqual(
            ['issuance', 'homeJurisdictionChange', 'encumbrance', 'liftingEncumbrance'],
            [event['updateType'] for event in history],
        )

    def test_privilege_history_multiple_privileges_get_independent_histories(self):
        provider = self.test_data_generator.generate_default_provider()
        license_data = self._license()
        ne_action = self._adverse_action(
            action_against='privilege',
            jurisdiction='ne',
            license_scope='single-state',
            start=ENCUMBRANCE_ON,
            adverse_action_id='22222222-2222-2222-2222-222222222222',
        )
        tx_action = self._adverse_action(
            action_against='privilege',
            jurisdiction='tx',
            license_scope='single-state',
            start=PRIVILEGE_ENCUMBRANCE_ON,
            adverse_action_id='33333333-3333-3333-3333-333333333333',
            recorded_at=datetime.fromisoformat('2023-05-20T11:00:00+00:00'),
        )
        provider_records = self._loaded(
            provider, license_data, ne_action, tx_action, self._home_jurisdiction_change()
        )

        ne_history = provider_records.construct_privilege_history(
            self._privilege('ne'),
            should_include_encumbrance_details=False,
        )
        tx_history = provider_records.construct_privilege_history(
            self._privilege('tx'),
            should_include_encumbrance_details=False,
        )

        ne_encumbrance = self._by_type(ne_history)['encumbrance'][0]
        tx_encumbrance = self._by_type(tx_history)['encumbrance'][0]
        self.assertEqual('2022-09-10', _history_value(ne_encumbrance['effectiveDate']))
        self.assertEqual('2023-05-20', _history_value(tx_encumbrance['effectiveDate']))
        self.assertNotIn('2023-05-20', [_history_value(event['effectiveDate']) for event in ne_history])
        self.assertNotIn('2022-09-10', [_history_value(event['effectiveDate']) for event in tx_history])
        for history in (ne_history, tx_history):
            change = self._by_type(history)['homeJurisdictionChange'][0]
            self.assertEqual('az', change['previousHomeJurisdiction'])
            self.assertEqual('oh', change['newHomeJurisdiction'])
