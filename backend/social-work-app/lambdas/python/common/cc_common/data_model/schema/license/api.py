# ruff: noqa: N801, N815, ARG002  invalid-name unused-argument
"""
Schema for API objects.
"""

from datetime import date

from marshmallow import EXCLUDE, ValidationError, pre_load, validates_schema
from marshmallow.fields import Boolean, Date, Email, List, Nested, Raw, String
from marshmallow.validate import Length, OneOf

from cc_common.config import config
from cc_common.data_model.schema.adverse_action.api import (
    AdverseActionGeneralResponseSchema,
    AdverseActionPublicResponseSchema,
)
from cc_common.data_model.schema.base_record import ForgivingSchema, StrictSchema
from cc_common.data_model.schema.common import (
    ActiveInactiveStatus,
    CCRequestSchema,
    CompactEligibilityStatus,
    ValidatesLicenseTypeMixin,
)
from cc_common.data_model.schema.fields import (
    ActiveInactive,
    Compact,
    CompactEligibility,
    InvestigationStatusField,
    ITUTE164PhoneNumber,
    Jurisdiction,
    LicenseScopeField,
    SocialSecurityNumber,
)
from cc_common.data_model.schema.investigation.api import InvestigationGeneralResponseSchema


class LicenseExpirationStatusMixin:
    """
    Mixin that corrects stale 'licenseStatus' values when loading license data.

    OpenSearch documents may have stale status values because the licenseStatus field is
    calculated at write time. If the dateOfExpiration has passed since the last update,
    the licenseStatus should be 'inactive' even if the stored value says 'active'.

    This mixin should be applied to license API response schemas that load data from
    OpenSearch or other sources where the status may be stale.
    """

    @pre_load
    def correct_expired_license_status(self, in_data, **kwargs):
        """Correct licenseStatus and compactEligibility if the license has expired."""
        if in_data.get('licenseStatus') != ActiveInactiveStatus.ACTIVE:
            # Already inactive, no correction needed
            return in_data

        date_of_expiration = in_data.get('dateOfExpiration')
        if date_of_expiration is None:
            return in_data

        # Parse the expiration date (handle both string and date objects)
        if isinstance(date_of_expiration, str):
            expiration_date = date.fromisoformat(date_of_expiration)
        else:
            expiration_date = date_of_expiration

        # If expired, correct the status to inactive and eligibility to ineligible
        if expiration_date < config.expiration_resolution_date:
            in_data['licenseStatus'] = ActiveInactiveStatus.INACTIVE
            in_data['compactEligibility'] = CompactEligibilityStatus.INELIGIBLE

        return in_data


class LicensePostRequestSchema(CCRequestSchema, StrictSchema, ValidatesLicenseTypeMixin):
    """
    Schema for license data as posted by a board staff-user

    Serialization direction:
    API -> load() -> Python
    """

    # Optional because a state that has already uploaded this practitioner's license record with their
    # SSN can identify them on subsequent uploads by their license number alone, which is always
    # required on this endpoint.
    ssn = SocialSecurityNumber(required=False, allow_none=False)
    # If provided, the system will migrate any records associated with this SSN over to the provider
    # associated with the `ssn` field, to correct a previously-uploaded incorrect SSN. This value is
    # stripped out before the license data leaves the SSN-scoped preprocessing path and is never persisted.
    previousSSN = SocialSecurityNumber(required=False, allow_none=False)
    licenseNumber = String(required=True, allow_none=False, validate=Length(1, 100))
    licenseScope = LicenseScopeField(required=True, allow_none=False)
    licenseStatusName = String(required=False, allow_none=False, validate=Length(1, 100))
    # Note that the two fields below, `licenseStatus` and `compactEligibility`, are stored
    # in the database as `jurisdictionUploadedLicenseStatus` and `jurisdictionUploadedCompactEligibility`.
    # This is to distinguish them from the `licenseStatus` and `compactEligibility` fields returned via the
    # API, which are dynamically calculated based on logic that includes the current time and the
    # license expiration date.
    licenseStatus = ActiveInactive(required=True, allow_none=False)
    compactEligibility = CompactEligibility(required=True, allow_none=False)

    compact = Compact(required=True, allow_none=False)
    jurisdiction = Jurisdiction(required=True, allow_none=False)
    licenseType = String(required=True, allow_none=False)
    givenName = String(required=True, allow_none=False, validate=Length(1, 100))
    middleName = String(required=False, allow_none=False, validate=Length(1, 100))
    familyName = String(required=True, allow_none=False, validate=Length(1, 100))
    altFamilyName = String(required=False, allow_none=False, validate=Length(1, 100))
    suffix = String(required=False, allow_none=False, validate=Length(1, 100))
    # These date values are determined by the license records uploaded by a state
    # they do not include a timestamp, so we use the Date field type
    dateOfIssuance = Date(required=True, allow_none=False)
    dateOfRenewal = Date(required=False, allow_none=False)
    dateOfExpiration = Date(required=True, allow_none=False)
    dateOfBirth = Date(required=True, allow_none=False)
    homeAddressStreet1 = String(required=True, allow_none=False, validate=Length(2, 100))
    homeAddressStreet2 = String(required=False, allow_none=False, validate=Length(1, 100))
    homeAddressCity = String(required=True, allow_none=False, validate=Length(2, 100))
    homeAddressState = String(required=True, allow_none=False, validate=Length(2, 100))
    homeAddressPostalCode = String(required=True, allow_none=False, validate=Length(5, 7))
    country = String(required=False, allow_none=False, validate=Length(1, 100))
    emailAddress = Email(required=False, allow_none=False, validate=Length(1, 100))
    phoneNumber = ITUTE164PhoneNumber(required=False, allow_none=False)
    militaryStatus = Boolean(required=False, allow_none=False)

    @validates_schema
    def validate_compact_eligibility(self, data, **_kwargs):
        if (
            data['licenseStatus'] == ActiveInactiveStatus.INACTIVE
            and data['compactEligibility'] == CompactEligibilityStatus.ELIGIBLE
        ):
            raise ValidationError(
                {'compactEligibility': ['compactEligibility cannot be eligible if licenseStatus is inactive.']}
            )

    @validates_schema
    def validate_previous_ssn_requires_ssn(self, data, **_kwargs):
        """previousSSN only has meaning as a correction of the ssn provided alongside it.

        This endpoint accepts uploads with no ssn at all, identifying the practitioner by license number
        instead. On such an upload there is no corrected SSN for previousSSN to correct to, so accepting it
        would silently do nothing.
        """
        if data.get('previousSSN') and not data.get('ssn'):
            raise ValidationError({'previousSSN': ['previousSSN may only be provided together with ssn.']})


class LicenseReportResponseSchema(ForgivingSchema):
    """
    License object fields, as included in ingest error reports to state operational staff.

    Serialization direction:
    Python -> load() -> API
    """

    compact = Compact(required=True, allow_none=False)
    jurisdiction = Jurisdiction(required=True, allow_none=False)
    licenseType = String(required=True, allow_none=False)
    licenseScope = LicenseScopeField(required=True, allow_none=False)
    licenseStatusName = String(required=False, allow_none=False, validate=Length(1, 100))
    licenseStatus = ActiveInactive(required=True, allow_none=False)
    jurisdictionUploadedLicenseStatus = ActiveInactive(required=True, allow_none=False)
    compactEligibility = CompactEligibility(required=True, allow_none=False)
    jurisdictionUploadedCompactEligibility = CompactEligibility(required=True, allow_none=False)
    licenseNumber = String(required=True, allow_none=False, validate=Length(1, 100))
    givenName = String(required=True, allow_none=False, validate=Length(1, 100))
    middleName = String(required=False, allow_none=False, validate=Length(1, 100))
    familyName = String(required=True, allow_none=False, validate=Length(1, 100))
    altFamilyName = String(required=False, allow_none=False, validate=Length(1, 100))
    suffix = String(required=False, allow_none=False, validate=Length(1, 100))
    dateOfIssuance = Raw(required=True, allow_none=False)
    dateOfRenewal = Raw(required=False, allow_none=False)
    dateOfExpiration = Raw(required=True, allow_none=False)
    country = String(required=False, allow_none=False, validate=Length(1, 100))
    militaryStatus = Boolean(required=False, allow_none=False)


LICENSE_HISTORY_UPDATE_TYPES = (
    'issuance',
    'renewal',
    'encumbrance',
    'liftingEncumbrance',
    'homeJurisdictionChange',
)


class LicenseHistoryEventPublicSchema(ForgivingSchema):
    """History event returned on a license in the public provider response."""

    updateType = String(required=True, allow_none=False, validate=OneOf(LICENSE_HISTORY_UPDATE_TYPES))
    effectiveDate = Raw(required=True, allow_none=False)
    createDate = Raw(required=True, allow_none=False)
    previousHomeJurisdiction = Jurisdiction(required=False, allow_none=False)
    newHomeJurisdiction = Jurisdiction(required=False, allow_none=False)


class LicenseHistoryEventSchema(LicenseHistoryEventPublicSchema):
    """History event returned on a license in the staff provider response."""

    npdbCategories = List(String(), required=False, allow_none=False)
    encumbranceType = String(required=False, allow_none=False)


class LicenseGeneralResponseSchema(LicenseExpirationStatusMixin, ForgivingSchema):
    """
    License object fields, as seen by staff users with only the 'readGeneral' permission.

    Serialization direction:
    Python -> load() -> API
    """

    providerId = Raw(required=True, allow_none=False)
    type = String(required=True, allow_none=False)
    dateOfUpdate = Raw(required=True, allow_none=False)
    compact = Compact(required=True, allow_none=False)
    jurisdiction = Jurisdiction(required=True, allow_none=False)
    licenseType = String(required=True, allow_none=False)
    licenseScope = LicenseScopeField(required=True, allow_none=False)
    licenseStatusName = String(required=False, allow_none=False, validate=Length(1, 100))
    licenseStatus = ActiveInactive(required=True, allow_none=False)
    jurisdictionUploadedLicenseStatus = ActiveInactive(required=True, allow_none=False)
    compactEligibility = CompactEligibility(required=True, allow_none=False)
    jurisdictionUploadedCompactEligibility = CompactEligibility(required=True, allow_none=False)
    licenseNumber = String(required=True, allow_none=False, validate=Length(1, 100))
    givenName = String(required=True, allow_none=False, validate=Length(1, 100))
    middleName = String(required=False, allow_none=False, validate=Length(1, 100))
    familyName = String(required=True, allow_none=False, validate=Length(1, 100))
    altFamilyName = String(required=False, allow_none=False, validate=Length(1, 100))
    suffix = String(required=False, allow_none=False, validate=Length(1, 100))
    dateOfIssuance = Raw(required=True, allow_none=False)
    dateOfRenewal = Raw(required=False, allow_none=False)
    dateOfExpiration = Raw(required=True, allow_none=False)
    homeAddressStreet1 = String(required=True, allow_none=False, validate=Length(2, 100))
    homeAddressStreet2 = String(required=False, allow_none=False, validate=Length(1, 100))
    homeAddressCity = String(required=True, allow_none=False, validate=Length(2, 100))
    homeAddressState = String(required=True, allow_none=False, validate=Length(2, 100))
    homeAddressPostalCode = String(required=True, allow_none=False, validate=Length(5, 7))
    country = String(required=False, allow_none=False, validate=Length(1, 100))
    emailAddress = Email(required=False, allow_none=False)
    phoneNumber = ITUTE164PhoneNumber(required=False, allow_none=False)
    militaryStatus = Boolean(required=False, allow_none=False)
    adverseActions = List(Nested(AdverseActionGeneralResponseSchema, required=False, allow_none=False))
    investigations = List(Nested(InvestigationGeneralResponseSchema, required=False, allow_none=False))
    history = List(Nested(LicenseHistoryEventSchema, required=False, allow_none=False))
    # This field is only set if the license is under investigation
    investigationStatus = InvestigationStatusField(required=False, allow_none=False)


class LicenseReadPrivateResponseSchema(LicenseExpirationStatusMixin, ForgivingSchema):
    """
    License object fields, as seen by staff users with only the 'readPrivate' permission.

    Serialization direction:
    Python -> load() -> API
    """

    providerId = Raw(required=True, allow_none=False)
    type = String(required=True, allow_none=False)
    dateOfUpdate = Raw(required=True, allow_none=False)
    compact = Compact(required=True, allow_none=False)
    jurisdiction = Jurisdiction(required=True, allow_none=False)
    licenseType = String(required=True, allow_none=False)
    licenseScope = LicenseScopeField(required=True, allow_none=False)
    licenseStatusName = String(required=False, allow_none=False, validate=Length(1, 100))
    licenseStatus = ActiveInactive(required=True, allow_none=False)
    jurisdictionUploadedLicenseStatus = ActiveInactive(required=True, allow_none=False)
    compactEligibility = CompactEligibility(required=True, allow_none=False)
    jurisdictionUploadedCompactEligibility = CompactEligibility(required=True, allow_none=False)
    licenseNumber = String(required=True, allow_none=False, validate=Length(1, 100))
    givenName = String(required=True, allow_none=False, validate=Length(1, 100))
    middleName = String(required=False, allow_none=False, validate=Length(1, 100))
    familyName = String(required=True, allow_none=False, validate=Length(1, 100))
    altFamilyName = String(required=False, allow_none=False, validate=Length(1, 100))
    suffix = String(required=False, allow_none=False, validate=Length(1, 100))
    dateOfIssuance = Raw(required=True, allow_none=False)
    dateOfRenewal = Raw(required=False, allow_none=False)
    dateOfExpiration = Raw(required=True, allow_none=False)
    homeAddressStreet1 = String(required=True, allow_none=False, validate=Length(2, 100))
    homeAddressStreet2 = String(required=False, allow_none=False, validate=Length(1, 100))
    homeAddressCity = String(required=True, allow_none=False, validate=Length(2, 100))
    homeAddressState = String(required=True, allow_none=False, validate=Length(2, 100))
    homeAddressPostalCode = String(required=True, allow_none=False, validate=Length(5, 7))
    country = String(required=False, allow_none=False, validate=Length(1, 100))
    emailAddress = Email(required=False, allow_none=False)
    phoneNumber = ITUTE164PhoneNumber(required=False, allow_none=False)
    militaryStatus = Boolean(required=False, allow_none=False)
    adverseActions = List(Nested(AdverseActionGeneralResponseSchema, required=False, allow_none=False))
    investigations = List(Nested(InvestigationGeneralResponseSchema, required=False, allow_none=False))
    history = List(Nested(LicenseHistoryEventSchema, required=False, allow_none=False))
    # This field is only set if the license is under investigation
    investigationStatus = InvestigationStatusField(required=False, allow_none=False)

    # these fields are specific to the read private role
    dateOfBirth = Raw(required=False, allow_none=False)
    ssnLastFour = String(required=False, allow_none=False, validate=Length(equal=4))


class LicenseOpenSearchDocumentSchema(LicenseGeneralResponseSchema):
    """
    License object fields for OpenSearch document indexing.

    Extends LicenseGeneralResponseSchema with the dateOfBirth field to enable
    authorized staff users to search providers by date of birth. This schema
    is used only for indexing into OpenSearch, not for API responses.

    Additionally, this schema includes the mostRecentLicenseForType field to indicate
    the most recent multi-state license for the provider for a specific license type.
    This allows filtering public search results to one multi-state license per type.

    Serialization direction:
    Python -> load() -> OpenSearch document
    """

    class Meta:
        # Marshmallow does not merge nested Meta classes across the inheritance chain — a child
        # Meta completely shadows the parent's Meta. Without restating unknown = EXCLUDE here,
        # ForgivingSchema.Meta.unknown would be ignored and unknown fields would cause errors
        # instead of being silently dropped.
        unknown = EXCLUDE
        # These fields are inherited from LicenseGeneralResponseSchema and are therefore *known*
        # to this schema — unknown = EXCLUDE above only drops fields that aren't declared at all.
        # Excluding them here prevents them from being written into the OpenSearch document, where
        # OpenSearch's dynamic mapping would make them searchable. We intentionally do not want
        # these fields to be searchable, and index mappings are only created once (at index
        # creation time), so removing a field from the mapping later would require a full
        # re-index.
        exclude = ('country', 'altFamilyName', 'militaryStatus')

    dateOfBirth = Raw(required=False, allow_none=False)
    mostRecentLicenseForType = Boolean(required=False, allow_none=False, load_default=False)


class LicensePublicResponseSchema(LicenseExpirationStatusMixin, ForgivingSchema):
    """
    License object fields, as seen by the public lookup endpoints.

    Serialization direction:
    Python -> load() -> API
    """

    type = String(required=True, allow_none=False)
    compact = Compact(required=True, allow_none=False)
    jurisdiction = Jurisdiction(required=True, allow_none=False)
    licenseType = String(required=True, allow_none=False)
    licenseScope = LicenseScopeField(required=True, allow_none=False)
    licenseStatus = ActiveInactive(required=True, allow_none=False)
    compactEligibility = CompactEligibility(required=True, allow_none=False)
    dateOfExpiration = Raw(required=True, allow_none=False)
    licenseNumber = String(required=True, allow_none=False, validate=Length(1, 100))
    country = String(required=False, allow_none=False, validate=Length(1, 100))
    altFamilyName = String(required=False, allow_none=False, validate=Length(1, 100))
    militaryStatus = Boolean(required=False, allow_none=False)
    adverseActions = List(Nested(AdverseActionPublicResponseSchema, required=False, allow_none=False))
    history = List(Nested(LicenseHistoryEventPublicSchema, required=False, allow_none=False))
