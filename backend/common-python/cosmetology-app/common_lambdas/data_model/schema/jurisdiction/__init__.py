# Copied from backend/cosmetology-app/lambdas/python/common/cc_common/data_model/schema/jurisdiction/__init__.py

# ruff: noqa: N801, N802, N815, ARG002 invalid-name unused-kwargs

from common_lambdas.data_model.schema.common import CCDataClass
from common_lambdas.data_model.schema.jurisdiction.jcc_jurisdiction import Jurisdiction  # noqa: F401
from common_lambdas.data_model.schema.jurisdiction.record import JurisdictionRecordSchema


# data class-based implementation
class JurisdictionConfigurationData(CCDataClass):
    """
    Class representing a Jurisdiction Configuration with getters and setters for all properties.
    This is the preferred way to work with jurisdiction configuration data.
    """

    # Define the record schema at the class level
    _record_schema = JurisdictionRecordSchema()

    # Can use setters to set field data
    _requires_data_at_construction = False

    @property
    def jurisdictionName(self) -> str:
        return self._data['jurisdictionName']

    @property
    def postalAbbreviation(self) -> str:
        return self._data['postalAbbreviation']

    @property
    def compact(self) -> str:
        return self._data['compact']

    @property
    def jurisdictionOperationsTeamEmails(self) -> list[str]:
        return self._data.get('jurisdictionOperationsTeamEmails', [])

    @property
    def jurisdictionAdverseActionsNotificationEmails(self) -> list[str]:
        return self._data.get('jurisdictionAdverseActionsNotificationEmails', [])

    @property
    def isLicenseDataLive(self) -> bool:
        """State-admin data-live flag. Persisted as licenseeRegistrationEnabled; see JurisdictionRecordSchema."""
        return self._data.get('isLicenseDataLive', False)
