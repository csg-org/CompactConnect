# ruff: noqa: N801, N815, ARG002  invalid-name unused-argument
from datetime import date
from urllib.parse import quote

from cc_common.config import config
from common_lambdas.data_model.schema.base_record import BaseRecordSchema, ForgivingSchema
from common_lambdas.data_model.schema.common import (
    ActiveInactiveStatus,
    ChangeHashMixin,
    CompactEligibilityStatus,
    LicenseEncumberedStatusEnum,
)
from common_lambdas.data_model.schema.fields import (
    UNKNOWN_JURISDICTION,
    ActiveInactive,
    Compact,
    CompactEligibility,
    CurrentHomeJurisdictionField,
    Jurisdiction,
    LicenseEncumberedStatusField,
    MilitaryStatusField,
    NationalProviderIdentifier,
    Set,
    UpdateType,
)
from common_lambdas.data_model.update_tier_enum import UpdateTierEnum
from marshmallow import post_dump, post_load, pre_dump, pre_load
from marshmallow.fields import UUID, AwareDateTime, Date, Email, List, Nested, String
from marshmallow.validate import Length, Regexp


class ProviderRecordSchema(BaseRecordSchema):
    """
    Schema for provider records in the provider data table

    Serialization direction:
    DB -> load() -> Python
    """

    _record_type = 'provider'

    # Provided fields
    providerId = UUID(required=True, allow_none=False)

    compact = Compact(required=True, allow_none=False)
    licenseJurisdiction = Jurisdiction(required=True, allow_none=False)

    jurisdictionUploadedLicenseStatus = ActiveInactive(required=True, allow_none=False)
    jurisdictionUploadedCompactEligibility = CompactEligibility(required=True, allow_none=False)

    # Calculated fields
    licenseStatus = ActiveInactive(required=True, allow_none=False)
    compactEligibility = CompactEligibility(required=True, allow_none=False)

    # optional field for setting encumbrance status
    encumberedStatus = LicenseEncumberedStatusField(required=False, allow_none=False)

    ssnLastFour = String(required=True, allow_none=False)
    npi = NationalProviderIdentifier(required=False, allow_none=False)
    givenName = String(required=True, allow_none=False, validate=Length(1, 100))
    middleName = String(required=False, allow_none=False, validate=Length(1, 100))
    familyName = String(required=True, allow_none=False, validate=Length(1, 100))
    suffix = String(required=False, allow_none=False, validate=Length(1, 100))
    # these dates are determined by the license records uploaded by a state
    # they do not include a timestamp, so we use the Date field type
    dateOfExpiration = Date(required=True, allow_none=False)
    dateOfBirth = Date(required=True, allow_none=False)
    compactConnectRegisteredEmailAddress = Email(required=False, allow_none=False)

    # Optional Email verification fields (only present if the provider has requested an email change)
    pendingEmailAddress = Email(required=False, allow_none=False)
    emailVerificationCode = String(required=False, allow_none=False, validate=Length(4, 4))
    emailVerificationExpiry = AwareDateTime(required=False, allow_none=False)

    # Optional fields for account recovery
    recoveryToken = String(required=False, allow_none=False)
    recoveryExpiry = AwareDateTime(required=False, allow_none=False)

    # Military audit status fields
    militaryStatus = MilitaryStatusField(required=False, allow_none=False)
    militaryStatusNote = String(required=False, allow_none=False)

    # Generated fields
    birthMonthDay = String(required=False, allow_none=False, validate=Regexp('^[0-1]{1}[0-9]{1}-[0-3]{1}[0-9]{1}'))
    privilegeJurisdictions = Set(String, required=False, allow_none=False, load_default=set())
    providerFamGivMid = String(required=False, allow_none=False, validate=Length(2, 400))
    providerDateOfUpdate = AwareDateTime(required=True, allow_none=False)

    # This field is set whenever the provider registers with the compact connect system,
    # or updates their home jurisdiction.
    currentHomeJurisdiction = CurrentHomeJurisdictionField(
        required=False, allow_none=False, load_default=UNKNOWN_JURISDICTION
    )

    @pre_load
    def _calculate_statuses(self, in_data, **_kwargs):
        """Determine the statuses of the record based on the expiration date"""
        in_data = self._calculate_license_status(in_data)
        return self._calculate_compact_eligibility(in_data)

    def _calculate_license_status(self, in_data, **_kwargs):
        """Determine the status of the license based on the expiration date"""
        in_data['licenseStatus'] = (
            ActiveInactiveStatus.ACTIVE
            if (
                in_data['jurisdictionUploadedLicenseStatus'] == ActiveInactiveStatus.ACTIVE
                and date.fromisoformat(in_data['dateOfExpiration']) >= config.expiration_resolution_date
                and in_data.get('encumberedStatus', LicenseEncumberedStatusEnum.UNENCUMBERED)
                == LicenseEncumberedStatusEnum.UNENCUMBERED
            )
            else ActiveInactiveStatus.INACTIVE
        )
        return in_data

    def _calculate_compact_eligibility(self, in_data, **_kwargs):
        """
        Providers are only eligible for the compact if their home jurisdiction says they are, none of their licenses
        are encumbered, and their license is active.
        """
        in_data['compactEligibility'] = (
            CompactEligibilityStatus.ELIGIBLE
            if (
                in_data['jurisdictionUploadedCompactEligibility'] == CompactEligibilityStatus.ELIGIBLE
                and in_data['licenseStatus'] == ActiveInactiveStatus.ACTIVE
                and in_data.get('encumberedStatus', LicenseEncumberedStatusEnum.UNENCUMBERED)
                == LicenseEncumberedStatusEnum.UNENCUMBERED
                # In the case of providers, if they have moved to a jurisdiction where they have no license which the
                # system knows about, they are considered ineligible as they cannot purchase privileges in that case.
                and in_data.get('currentHomeJurisdiction', UNKNOWN_JURISDICTION) == in_data['licenseJurisdiction']
            )
            else CompactEligibilityStatus.INELIGIBLE
        )
        return in_data

    @pre_dump
    def remove_calculated_fields(self, in_data, **_kwargs):
        """Remove the calculated status fields before dumping to the database"""
        in_data.pop('status', None)
        in_data.pop('licenseStatus', None)
        in_data.pop('compactEligibility', None)
        return in_data

    @pre_dump
    def generate_pk_sk(self, in_data, **kwargs):  # noqa: ARG001 unused-argument
        in_data['pk'] = f'{in_data["compact"]}#PROVIDER#{in_data["providerId"]}'
        in_data['sk'] = f'{in_data["compact"]}#PROVIDER'
        return in_data

    @pre_dump
    def populate_birth_month_day(self, in_data, **kwargs):  # noqa: ARG001 unused-argument
        in_data['birthMonthDay'] = in_data['dateOfBirth'].strftime('%m-%d')
        return in_data

    @pre_dump
    def populate_prov_date_of_update(self, in_data, **kwargs):  # noqa: ARG001 unused-argument
        in_data['providerDateOfUpdate'] = in_data['dateOfUpdate']
        return in_data

    @post_load
    def drop_prov_date_of_update(self, in_data, **kwargs):  # noqa: ARG001 unused-argument
        del in_data['providerDateOfUpdate']
        return in_data

    @pre_dump
    def populate_fam_giv_mid(self, in_data, **kwargs):  # noqa: ARG001 unused-argument
        in_data['providerFamGivMid'] = '#'.join(
            # make names on GSI lowercase for case-insensitive search
            (
                quote(in_data['familyName'].lower()),
                quote(in_data['givenName'].lower()),
                quote(in_data.get('middleName', '').lower()),
            ),
        )
        return in_data

    @pre_dump
    def remove_empty_privilege_jurisdictions(self, in_data, **kwargs):  # noqa: ARG001 unused-argument
        # DynamoDB doesn't accept empty sets, so remove privilegeJurisdictions if empty
        if 'privilegeJurisdictions' in in_data and not in_data['privilegeJurisdictions']:
            del in_data['privilegeJurisdictions']
        return in_data

    @post_load
    def drop_fam_giv_mid(self, in_data, **kwargs):  # noqa: ARG001 unused-argument
        del in_data['providerFamGivMid']
        return in_data


_EXCLUDED_UPLOADED_STATUS_FIELDS = (
    'jurisdictionUploadedLicenseStatus',
    'jurisdictionUploadedCompactEligibility',
)


@BaseRecordSchema.register_schema('provider')
class PsypactProviderRecordSchema(ProviderRecordSchema):
    """Provider record used by PSYPACT.

    A person can register before any license exists. License status stays on the license
    record. The two jurisdiction-uploaded fields are not stored on the provider item.
    License summary fields remain when the item already has them.
    """

    class Meta(ProviderRecordSchema.Meta):
        exclude = _EXCLUDED_UPLOADED_STATUS_FIELDS

    licenseJurisdiction = Jurisdiction(required=False, allow_none=False)
    licenseStatus = ActiveInactive(required=False, allow_none=False)
    compactEligibility = CompactEligibility(required=False, allow_none=False)
    ssnLastFour = String(required=False, allow_none=False)
    dateOfExpiration = Date(required=False, allow_none=False)
    dateOfBirth = Date(required=False, allow_none=False)
    providerDateOfUpdate = AwareDateTime(required=False, allow_none=False)

    @pre_load
    def _calculate_statuses(self, in_data, **kwargs):  # noqa: ARG002 unused-argument
        """Calculate license status only when the raw item still has the source fields."""
        if 'jurisdictionUploadedLicenseStatus' not in in_data or 'dateOfExpiration' not in in_data:
            return in_data
        if 'jurisdictionUploadedCompactEligibility' not in in_data:
            return self._calculate_license_status(in_data)
        return super()._calculate_statuses(in_data)

    @pre_dump
    def populate_birth_month_day(self, in_data, **kwargs):
        if in_data.get('dateOfBirth') is None:
            return in_data
        return super().populate_birth_month_day(in_data, **kwargs)

    @post_load
    def drop_prov_date_of_update(self, in_data, **kwargs):
        in_data.pop('providerDateOfUpdate', None)
        return in_data

    @post_load
    def drop_fam_giv_mid(self, in_data, **kwargs):
        in_data.pop('providerFamGivMid', None)
        return in_data


def register_psypact_provider_schema() -> None:
    """Register the PSYPACT provider schema again.

    Importing the shared JCC provider record registers its own schema for type
    ``provider`` and replaces this one. The shared data classes also keep their
    own schema instances. Encumbrance loads the provider through the shared
    ``ProviderData`` instance, and ending a military affiliation writes history
    through the JCC ``ProviderUpdateData`` instance. Point those at the PSYPACT
    schemas so a provider stored without the jurisdiction-uploaded fields still loads.
    """
    from common_lambdas.data_model.schema.provider import ProviderData as SharedProviderData
    from common_lambdas.data_model.schema.provider.jcc_provider import ProviderData as JccProviderData
    from common_lambdas.data_model.schema.provider.jcc_provider import ProviderUpdateData as JccProviderUpdateData

    BaseRecordSchema.register_schema('provider')(PsypactProviderRecordSchema)
    provider_schema = getattr(register_psypact_provider_schema, 'provider_schema', None)
    if provider_schema is None:
        provider_schema = PsypactProviderRecordSchema()
        register_psypact_provider_schema.provider_schema = provider_schema
    update_schema = getattr(register_psypact_provider_schema, 'provider_update_schema', None)
    if update_schema is None:
        update_schema = ProviderUpdateRecordSchema()
        register_psypact_provider_schema.provider_update_schema = update_schema
    SharedProviderData._record_schema = provider_schema  # noqa: SLF001 shared class attribute is the load schema
    JccProviderData._record_schema = provider_schema  # noqa: SLF001 shared class attribute is the load schema
    JccProviderUpdateData._record_schema = update_schema  # noqa: SLF001 shared class attribute is the load schema


class ProviderUpdatePreviousRecordSchema(ForgivingSchema):
    """
    A snapshot of a previous state of a provider record

    Serialization direction:
    DB -> load() -> Python
    """

    providerId = UUID(required=True, allow_none=False)
    compact = Compact(required=True, allow_none=False)
    licenseJurisdiction = Jurisdiction(required=True, allow_none=False)
    jurisdictionUploadedLicenseStatus = ActiveInactive(required=True, allow_none=False)
    jurisdictionUploadedCompactEligibility = CompactEligibility(required=True, allow_none=False)
    encumberedStatus = LicenseEncumberedStatusField(required=False, allow_none=False)
    ssnLastFour = String(required=True, allow_none=False)
    npi = NationalProviderIdentifier(required=False, allow_none=False)
    givenName = String(required=True, allow_none=False, validate=Length(1, 100))
    middleName = String(required=False, allow_none=False, validate=Length(1, 100))
    familyName = String(required=True, allow_none=False, validate=Length(1, 100))
    suffix = String(required=False, allow_none=False, validate=Length(1, 100))
    dateOfExpiration = Date(required=True, allow_none=False)
    dateOfBirth = Date(required=True, allow_none=False)
    compactConnectRegisteredEmailAddress = Email(required=False, allow_none=False)
    militaryStatus = MilitaryStatusField(required=False, allow_none=False)
    militaryStatusNote = String(required=False, allow_none=False)

    currentHomeJurisdiction = CurrentHomeJurisdictionField(required=False, allow_none=False)
    dateOfUpdate = AwareDateTime(required=True, allow_none=False)


class PsypactProviderUpdatePreviousRecordSchema(ProviderUpdatePreviousRecordSchema):
    """Provider history values. The jurisdiction-uploaded fields are not part of the provider item."""

    class Meta(ProviderUpdatePreviousRecordSchema.Meta):
        exclude = _EXCLUDED_UPLOADED_STATUS_FIELDS

    licenseJurisdiction = Jurisdiction(required=False, allow_none=False)
    ssnLastFour = String(required=False, allow_none=False)
    dateOfExpiration = Date(required=False, allow_none=False)
    dateOfBirth = Date(required=False, allow_none=False)


@BaseRecordSchema.register_schema('providerUpdate')
class ProviderUpdateRecordSchema(BaseRecordSchema, ChangeHashMixin):
    """
    Schema for provider update history records in the provider data table

    Serialization direction:
    DB -> load() -> Python
    """

    _record_type = 'providerUpdate'

    updateType = UpdateType(required=True, allow_none=False)
    providerId = UUID(required=True, allow_none=False)
    compact = Compact(required=True, allow_none=False)
    previous = Nested(PsypactProviderUpdatePreviousRecordSchema, required=True, allow_none=False)
    # this tracks when the update record was created
    createDate = AwareDateTime(required=True, allow_none=False)
    # We'll allow any fields that can show up in the previous field to be here as well, but none are required
    updatedValues = Nested(PsypactProviderUpdatePreviousRecordSchema(partial=True), required=True, allow_none=False)
    # List of field names that were present in the previous record but removed in the update
    removedValues = List(String(), required=False, allow_none=False)

    @post_dump  # Must be _post_ dump so we have values that are more easily hashed
    def generate_pk_sk(self, in_data, **kwargs):  # noqa: ARG001 unused-argument
        in_data['pk'] = f'{in_data["compact"]}#PROVIDER#{in_data["providerId"]}'
        # This needs to include an iso formatted datetime string and a hash of the changes
        # to the record. We'll use the createDate and the hash of the updatedValues
        # field for this.
        # Provider update records are considered a tier 2 update. Privilege updates are tier 1 because they are accessed
        # most frequently. Provider update records are not generated often, so it is more performant to place them at
        # tier 2, with license updates being the last tier 3.
        change_hash = self.hash_changes(in_data)
        in_data['sk'] = (
            f'{in_data["compact"]}#UPDATE#{UpdateTierEnum.TIER_TWO}#provider/{in_data["createDate"]}/{change_hash}'
        )
        return in_data
