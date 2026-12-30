from cc_common.config import logger
from cc_common.utils import logger_inject_kwargs
from common_lambdas.data_model.update_tier_enum import UpdateTierEnum


@logger_inject_kwargs(logger, 'compact', 'provider_id')
def get_provider_information(compact: str, provider_id: str, *, is_public_response: bool = False) -> dict:
    """Common method to get provider information by compact and provider id.

    Currently, this is used by staff-users to get information for a specific provider,
    provider-users to get their own information, and the public lookup api to get a filtered response.

    Public responses omit licenses from jurisdictions that are not data-live. Staff reads and the
    signed-in practitioner read stay in staff mode.

    :param compact: Compact the provider belongs to.
    :param provider_id: The provider's unique identifier.
    :param is_public_response: When true, keep only data-live licenses.
    :return: Provider profile information.
    """
    # Collect all main provider records and privilege update records, which are included in tier one.
    # bind_psypact_schemas_and_config() replaces this singleton with PsypactConfig before the handler runs.
    # The local cc_common config still builds ProviderUserRecords, which has no authorizations.
    from common_lambdas.config import config as runtime_config

    provider_user_records = runtime_config.data_client.get_provider_user_records(
        compact=compact, provider_id=provider_id, include_update_tier=UpdateTierEnum.TIER_ONE
    )
    response = provider_user_records.generate_api_response_object(is_public_response=is_public_response)
    # Stored privilege authorizations belong to the older provider record. The shared
    # record generates privileges at read and does not carry that method.
    approved_authorizations = getattr(provider_user_records, 'approved_authorizations', None)
    if approved_authorizations is not None:
        response['authorizations'] = approved_authorizations()
    return response
