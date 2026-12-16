"""Return the fees and Accept.js fields for one compact.

The transaction key stays in Secrets Manager. This response reads only the public
fields stored on the compact configuration item.
"""

from cc_common.psypact_api_handler import api_handler_psypact
from cc_common.utils import get_provider_user_attributes_from_authorizer_claims
from common_lambdas import config as config_module
from common_lambdas.exceptions import CCAccessDeniedException, CCInvalidRequestException

from handlers.application_fees import application_fee_catalog

_MISSING_CREDENTIALS = 'Sandbox payment credentials have to be uploaded first.'


def _config():
    return config_module.config


def _path(event, name: str) -> str:
    value = (event.get('pathParameters') or {}).get(name)
    if not value:
        raise CCInvalidRequestException(f'Missing {name}')
    return value


def _public_fields(compact: str) -> dict:
    item = _config().compact_configuration_table.get_item(
        Key={'pk': f'{compact}#CONFIGURATION', 'sk': f'{compact}#CONFIGURATION'},
    ).get('Item')
    stored = (item or {}).get('paymentProcessorPublicFields') or {}
    api_login_id = stored.get('apiLoginId')
    public_client_key = stored.get('publicClientKey')
    if not api_login_id or not public_client_key:
        raise CCInvalidRequestException(_MISSING_CREDENTIALS)
    return {'apiLoginId': api_login_id, 'publicClientKey': public_client_key}


@api_handler_psypact
def get_application_configuration(event, context):  # noqa: ARG001 unused-argument
    """GET the fee catalog, sandbox flag, and public merchant fields."""
    claim_compact, _provider_id = get_provider_user_attributes_from_authorizer_claims(event)
    compact = _path(event, 'compact')
    if claim_compact != compact:
        raise CCAccessDeniedException('Forbidden access attempt!')
    return {
        'applicationFees': application_fee_catalog(),
        'isSandbox': _config().environment_name != 'prod',
        'paymentProcessorPublicFields': _public_fields(compact),
    }
