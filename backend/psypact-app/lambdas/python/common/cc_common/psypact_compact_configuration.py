"""PSYPACT compact configuration reads that the shared client does not provide."""

from boto3.dynamodb.conditions import Key
from common_lambdas.config import logger
from common_lambdas.data_model.compact_configuration_client import CompactConfigurationClient
from common_lambdas.data_model.schema.jurisdiction.record import LICENSE_DATA_LIVE_DYNAMO_ATTRIBUTE


class PsypactCompactConfigurationClient(CompactConfigurationClient):
    """Shared compact configuration client plus the data-live jurisdiction query public search uses."""

    def get_data_live_jurisdictions(self, compact: str) -> list[str]:
        """Postal abbreviations whose stored licenseeRegistrationEnabled flag is true."""
        logger.info('Getting data-live jurisdictions', compact=compact)

        postals: set[str] = set()
        query_kwargs = {
            'KeyConditionExpression': Key('pk').eq(f'{compact}#CONFIGURATION')
            & Key('sk').begins_with(f'{compact}#JURISDICTION#'),
            'ProjectionExpression': f'postalAbbreviation, {LICENSE_DATA_LIVE_DYNAMO_ATTRIBUTE}',
        }
        while True:
            response = self.config.compact_configuration_table.query(**query_kwargs)
            for item in response.get('Items', []):
                postal_abbreviation = item.get('postalAbbreviation')
                if postal_abbreviation and item.get(LICENSE_DATA_LIVE_DYNAMO_ATTRIBUTE) is True:
                    postals.add(postal_abbreviation.lower())
            last_evaluated_key = response.get('LastEvaluatedKey')
            if not last_evaluated_key:
                return sorted(postals)
            query_kwargs['ExclusiveStartKey'] = last_evaluated_key
