from uuid import UUID

from boto3.dynamodb.conditions import Key
from common_lambdas.config import logger
from common_lambdas.data_model.data_client import DataClient
from common_lambdas.data_model.jcc_data_client_mixin import JccDataClientMixin
from common_lambdas.data_model.update_tier_enum import UpdateTierEnum
from common_lambdas.exceptions import CCNotFoundException
from common_lambdas.utils import logger_inject_kwargs

from cc_common.data_model.schema.provider.record import register_psypact_provider_schema
from cc_common.psypact_records import PsypactProviderUserRecords

# Importing the JCC mixin loads jcc_provider_record, which registers its own provider schema.
register_psypact_provider_schema()


class PsypactDataClient(JccDataClientMixin, DataClient):
    """Cosmetology DataClient plus selected JCC DataClient methods, returning PSYPACT records."""

    @logger_inject_kwargs(logger, 'compact', 'provider_id')
    def get_provider_user_records(
        self,
        compact: str,
        provider_id: UUID,
        consistent_read: bool = False,
        include_update_tier: UpdateTierEnum | None = None,
    ) -> PsypactProviderUserRecords:
        # The shared method builds ProviderUserRecords, which loads the provider with the
        # Cosmetology schema before this class can use the PSYPACT schema.
        if include_update_tier is None:
            sk_condition = Key('sk').begins_with(f'{compact}#PROVIDER')
        else:
            next_tier = int(include_update_tier) + 1
            sk_condition = Key('sk').lt(f'{compact}#UPDATE#{next_tier}')

        items: list[dict] = []
        last_evaluated_key = None
        while True:
            pagination = {'ExclusiveStartKey': last_evaluated_key} if last_evaluated_key else {}
            query_resp = self.config.provider_table.query(
                Select='ALL_ATTRIBUTES',
                KeyConditionExpression=Key('pk').eq(f'{compact}#PROVIDER#{provider_id}') & sk_condition,
                ConsistentRead=consistent_read,
                **pagination,
            )
            items.extend(query_resp.get('Items', []))
            last_evaluated_key = query_resp.get('LastEvaluatedKey')
            if not last_evaluated_key:
                break
        if not items:
            raise CCNotFoundException('Provider not found')
        return PsypactProviderUserRecords(items)
