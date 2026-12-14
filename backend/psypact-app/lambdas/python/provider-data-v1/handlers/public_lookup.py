from aws_lambda_powertools.utilities.typing import LambdaContext
from cc_common.config import config, logger
from cc_common.data_model.psypact_privilege_schema import PsypactJccProviderPublicResponseSchema
from cc_common.data_model.schema.provider.api import QueryProvidersRequestSchema
from cc_common.utils import api_handler, delayed_function
from common_lambdas.exceptions import CCInvalidRequestException, CCNotFoundException
from marshmallow import ValidationError

from . import get_provider_information


@api_handler
def public_query_providers(event: dict, context: LambdaContext):  # noqa: ARG001 unused-argument
    """Query providers data
    :param event: Standard API Gateway event, API schema documented in the CDK ApiStack
    :param LambdaContext context:
    """
    compact = event['pathParameters']['compact']

    # Parse and validate the request body using the schema to strip whitespace
    try:
        schema = QueryProvidersRequestSchema()
        body = schema.loads(event['body'])
    except ValidationError as e:
        logger.warning('Invalid request body', errors=e.messages)
        raise CCInvalidRequestException(f'Invalid request: {e.messages}') from e

    query = body.get('query', {})
    if 'providerId' in query.keys():
        provider_id = query['providerId']
        query = {'providerId': provider_id}
        resp = config.data_client.get_provider(
            compact=compact,
            provider_id=provider_id,
            pagination=body.get('pagination'),
            detail=False,
        )
        resp['query'] = query

    else:
        if 'givenName' in query.keys() and 'familyName' not in query.keys():
            raise CCInvalidRequestException('familyName is required if givenName is provided')
        provider_name = None
        if 'familyName' in query.keys():
            provider_name = (query.get('familyName'), query.get('givenName'))

        jurisdiction = query.get('jurisdiction')

        if jurisdiction:
            # If the request is for a jurisdiction that is not live yet in the compact,
            # we return empty results to reduce the number of queries made
            # otherwise the request will search through the entire data set
            if not config.compact_configuration_client.is_jurisdiction_live_in_compact(compact, jurisdiction):
                logger.info(
                    'Jurisdiction is not live in compact, returning empty results',
                    compact=compact,
                    jurisdiction=jurisdiction,
                )
                return {
                    'query': query,
                    'sorting': body.get('sorting', {}),
                    'providers': [],
                    'pagination': body.get('pagination', {}),
                }

        sorting = body.get('sorting', {})
        sorting_key = sorting.get('key')

        sort_direction = sorting.get('direction', 'ascending')
        scan_forward = sort_direction == 'ascending'

        match sorting_key:
            case None | 'familyName':
                resp = {
                    'query': query,
                    'sorting': {'key': 'familyName', 'direction': sort_direction},
                    **config.data_client.get_providers_sorted_by_family_name(
                        compact=compact,
                        jurisdiction=jurisdiction,
                        provider_name=provider_name,
                        scan_forward=scan_forward,
                        exclude_providers_without_privileges=True,
                        pagination=body.get('pagination'),
                    ),
                }
            case 'dateOfUpdate':
                if provider_name is not None:
                    raise CCInvalidRequestException(
                        'givenName and familyName are not supported for sorting by dateOfUpdate',
                    )
                resp = {
                    'query': query,
                    'sorting': {'key': 'dateOfUpdate', 'direction': sort_direction},
                    **config.data_client.get_providers_sorted_by_updated(
                        compact=compact,
                        jurisdiction=jurisdiction,
                        scan_forward=scan_forward,
                        only_providers_with_privileges=True,
                        pagination=body.get('pagination'),
                    ),
                }
            case _:
                # This shouldn't happen unless our api validation gets misconfigured
                raise CCInvalidRequestException(f"Invalid sort key: '{sorting_key}'")
    # Convert generic field to more specific one for this API and sanitize data
    unsanitized_providers = resp.pop('items', [])
    # for the public query endpoint, we only return publicly available data
    public_schema = PsypactJccProviderPublicResponseSchema()
    sanitized_providers = [public_schema.load(provider) for provider in unsanitized_providers]

    resp['providers'] = sanitized_providers

    return resp


@api_handler
@delayed_function(delay_seconds=1.0)
def public_get_provider(event: dict, context: LambdaContext):  # noqa: ARG001 unused-argument
    """Return one provider's data
    :param event: Standard API Gateway event, API schema documented in the CDK ApiStack
    :param LambdaContext context:
    """
    try:
        compact = event['pathParameters']['compact']
        provider_id = event['pathParameters']['providerId']
    except (KeyError, TypeError) as e:
        # This shouldn't happen without miss-configuring the API, but we'll handle it, anyway
        logger.error(f'Missing parameter: {e}')
        raise CCInvalidRequestException('Missing required field') from e

    with logger.append_context_keys(compact=compact, provider_id=provider_id):
        provider_information = get_provider_information(
            compact=compact, provider_id=provider_id, is_public_response=True
        )
        if not provider_information.get('privileges'):
            # Only return providers with privileges to the public endpoint
            raise CCNotFoundException('Provider not found')

        public_schema = PsypactJccProviderPublicResponseSchema()
        return public_schema.load(provider_information)
