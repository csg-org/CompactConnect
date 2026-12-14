# ruff: noqa: N801, N815, ARG002  invalid-name unused-argument
"""PSYPACT extensions of the shared privilege response schemas.

Copied handlers import the provider response schemas by name and filter records
through them. ForgivingSchema drops any field those schemas do not declare, so
these subclasses are bound over the shared names when this module is imported.
"""

import cc_common.data_model.schema.license.api as license_api
import common_lambdas.data_model.schema.privilege.api as privilege_api
import common_lambdas.data_model.schema.provider.api as provider_api
import common_lambdas.data_model.schema.provider.jcc_provider_api as jcc_provider_api
from cc_common.schema.authorization import AUTHORIZATION_TYPES
from common_lambdas.data_model.schema.base_record import ForgivingSchema
from common_lambdas.data_model.schema.fields import ActiveInactive, CompactEligibility, Jurisdiction
from common_lambdas.data_model.schema.license.api import LicensePublicResponseSchema
from marshmallow.fields import Boolean, List, Nested, Raw, String
from marshmallow.validate import Length, OneOf, Regexp

_installed = False


def _authorization_type():
    return String(required=False, allow_none=False, validate=OneOf(AUTHORIZATION_TYPES))


class PsypactPrivilegeGeneralResponseSchema(privilege_api.PrivilegeGeneralResponseSchema):
    """Staff readGeneral privilege, plus the authorization that generated it."""

    privilegeAuthorizationType = _authorization_type()


class PsypactPrivilegeReadPrivateResponseSchema(privilege_api.PrivilegeReadPrivateResponseSchema):
    """Staff readPrivate privilege, plus the authorization that generated it."""

    privilegeAuthorizationType = _authorization_type()


class PsypactPrivilegePublicResponseSchema(privilege_api.PrivilegePublicResponseSchema):
    """Public privilege, plus the authorization that generated it."""

    privilegeAuthorizationType = _authorization_type()


def _privilege_list(schema_cls):
    return List(Nested(schema_cls(), required=False, allow_none=False))


class ProviderAuthorizationResponseSchema(ForgivingSchema):
    """One approved APIT or TAP authorization on the provider detail response."""

    authorizationType = String(required=True, allow_none=False, validate=OneOf(AUTHORIZATION_TYPES))
    dateOfExpiration = String(required=True, allow_none=False)
    isActive = Boolean(required=True, allow_none=False)


def _authorizations():
    return List(Nested(ProviderAuthorizationResponseSchema), required=False, allow_none=False)


_EXCLUDED_UPLOADED_STATUS_FIELDS = (
    'jurisdictionUploadedLicenseStatus',
    'jurisdictionUploadedCompactEligibility',
)


class _PsypactStaffProviderResponse(ForgivingSchema):
    """Staff provider response. Jurisdiction-uploaded status stays off the provider.

    A registered provider may have no license yet. License summary fields stay when present.
    """

    class Meta(ForgivingSchema.Meta):
        exclude = _EXCLUDED_UPLOADED_STATUS_FIELDS

    licenseJurisdiction = Jurisdiction(required=False, allow_none=False)
    licenseStatus = ActiveInactive(required=False, allow_none=False)
    compactEligibility = CompactEligibility(required=False, allow_none=False)
    dateOfExpiration = Raw(required=False, allow_none=False)
    providerDateOfUpdate = Raw(required=False, allow_none=False)
    birthMonthDay = String(required=False, allow_none=False, validate=Regexp('^[0-1]{1}[0-9]{1}-[0-3]{1}[0-9]{1}'))


class _PsypactPublicProviderResponse(ForgivingSchema):
    """Public provider response. The public schema does not return jurisdiction-uploaded status."""

    class Meta(ForgivingSchema.Meta):
        exclude = _EXCLUDED_UPLOADED_STATUS_FIELDS

    jurisdictionUploadedLicenseStatus = ActiveInactive(required=False, allow_none=False)
    jurisdictionUploadedCompactEligibility = CompactEligibility(required=False, allow_none=False)
    licenseJurisdiction = Jurisdiction(required=False, allow_none=False)
    licenseStatus = ActiveInactive(required=False, allow_none=False)
    compactEligibility = CompactEligibility(required=False, allow_none=False)


class PsypactProviderGeneralResponseSchema(_PsypactStaffProviderResponse, provider_api.ProviderGeneralResponseSchema):
    privileges = _privilege_list(PsypactPrivilegeGeneralResponseSchema)
    authorizations = _authorizations()


class PsypactProviderReadPrivateResponseSchema(
    _PsypactStaffProviderResponse, provider_api.ProviderReadPrivateResponseSchema
):
    dateOfBirth = Raw(required=False, allow_none=False)
    ssnLastFour = String(required=False, allow_none=False, validate=Length(equal=4))
    privileges = _privilege_list(PsypactPrivilegeReadPrivateResponseSchema)
    authorizations = _authorizations()


class PsypactProviderPublicResponseSchema(_PsypactPublicProviderResponse, provider_api.ProviderPublicResponseSchema):
    privileges = _privilege_list(PsypactPrivilegePublicResponseSchema)


class PsypactProviderOpenSearchDocumentSchema(
    _PsypactStaffProviderResponse, provider_api.ProviderOpenSearchDocumentSchema
):
    privileges = _privilege_list(PsypactPrivilegeGeneralResponseSchema)


class PsypactJccProviderGeneralResponseSchema(
    _PsypactStaffProviderResponse, jcc_provider_api.ProviderGeneralResponseSchema
):
    privileges = _privilege_list(PsypactPrivilegeGeneralResponseSchema)
    authorizations = _authorizations()


class PsypactJccProviderReadPrivateResponseSchema(
    _PsypactStaffProviderResponse, jcc_provider_api.ProviderReadPrivateResponseSchema
):
    dateOfBirth = Raw(required=False, allow_none=False)
    ssnLastFour = String(required=False, allow_none=False, validate=Length(equal=4))
    privileges = _privilege_list(PsypactPrivilegeReadPrivateResponseSchema)
    authorizations = _authorizations()


class PsypactJccProviderPublicResponseSchema(
    _PsypactPublicProviderResponse, jcc_provider_api.ProviderPublicResponseSchema
):
    """Public provider detail.

    Privileges are generated, so this uses the generated-privilege schema rather than the
    purchase schema that requires a privilege id and issuance dates. Licenses use the public
    license fields.
    """

    privileges = _privilege_list(PsypactPrivilegePublicResponseSchema)
    licenses = _privilege_list(LicensePublicResponseSchema)


class PsypactProviderDetailGeneralResponseSchema(
    _PsypactStaffProviderResponse, jcc_provider_api.ProviderGeneralResponseSchema
):
    """Provider detail for a readGeneral caller.

    Privileges are generated, so this uses the generated-privilege schema rather than the
    purchase schema that requires a privilege id and issuance dates.
    """

    licenses = _privilege_list(license_api.LicenseGeneralResponseSchema)
    privileges = _privilege_list(PsypactPrivilegeGeneralResponseSchema)
    authorizations = _authorizations()


class PsypactProviderDetailReadPrivateResponseSchema(
    _PsypactStaffProviderResponse, jcc_provider_api.ProviderReadPrivateResponseSchema
):
    """Provider detail for a readPrivate caller.

    Privileges are generated, so this uses the generated-privilege schema rather than the
    purchase schema that requires a privilege id and issuance dates.
    """

    dateOfBirth = Raw(required=False, allow_none=False)
    ssnLastFour = String(required=False, allow_none=False, validate=Length(equal=4))
    licenses = _privilege_list(license_api.LicenseReadPrivateResponseSchema)
    privileges = _privilege_list(PsypactPrivilegeReadPrivateResponseSchema)
    authorizations = _authorizations()


def install_psypact_privilege_schemas() -> None:
    """Point copied handler imports at the PSYPACT privilege schemas."""
    global _installed
    if _installed:
        return

    from cc_common.data_model.schema.provider.record import PsypactProviderRecordSchema
    from common_lambdas.data_model.schema.base_record import BaseRecordSchema

    BaseRecordSchema.register_schema('provider')(PsypactProviderRecordSchema)

    privilege_api.PrivilegeGeneralResponseSchema = PsypactPrivilegeGeneralResponseSchema
    privilege_api.PrivilegeReadPrivateResponseSchema = PsypactPrivilegeReadPrivateResponseSchema
    privilege_api.PrivilegePublicResponseSchema = PsypactPrivilegePublicResponseSchema

    provider_api.ProviderGeneralResponseSchema = PsypactProviderGeneralResponseSchema
    provider_api.ProviderReadPrivateResponseSchema = PsypactProviderReadPrivateResponseSchema
    provider_api.ProviderPublicResponseSchema = PsypactProviderPublicResponseSchema
    provider_api.ProviderOpenSearchDocumentSchema = PsypactProviderOpenSearchDocumentSchema

    jcc_provider_api.ProviderGeneralResponseSchema = PsypactJccProviderGeneralResponseSchema
    jcc_provider_api.ProviderReadPrivateResponseSchema = PsypactJccProviderReadPrivateResponseSchema
    jcc_provider_api.ProviderPublicResponseSchema = PsypactJccProviderPublicResponseSchema
    _installed = True
