"""Put the current application attestations into the compact configuration table."""

import os

import boto3

from cc_common.applicants.application_attestations import SECTION_ATTESTATION_IDS


def seed_application_attestations(compact: str = 'psypact') -> None:
    """Write version 1 of every application attestation. A second call replaces those items."""
    table_name = os.environ.setdefault('COMPACT_CONFIGURATION_TABLE_NAME', 'compact-configuration-table')
    client = boto3.client('dynamodb')
    if table_name not in client.list_tables()['TableNames']:
        boto3.resource('dynamodb').create_table(
            TableName=table_name,
            BillingMode='PAY_PER_REQUEST',
            AttributeDefinitions=[
                {'AttributeName': 'pk', 'AttributeType': 'S'},
                {'AttributeName': 'sk', 'AttributeType': 'S'},
            ],
            KeySchema=[
                {'AttributeName': 'pk', 'KeyType': 'HASH'},
                {'AttributeName': 'sk', 'KeyType': 'RANGE'},
            ],
        )
        client.get_waiter('table_exists').wait(TableName=table_name)

    from common_lambdas.data_model.schema.attestation.record import AttestationRecordSchema

    table = boto3.resource('dynamodb').Table(table_name)
    schema = AttestationRecordSchema()
    for section_name, attestation_ids in SECTION_ATTESTATION_IDS.items():
        for attestation_id in attestation_ids:
            table.put_item(
                Item=schema.dump(
                    {
                        'attestationId': attestation_id,
                        'compact': compact,
                        'version': '1',
                        'dateCreated': '2026-01-01T00:00:00+00:00',
                        'text': f'Text for {attestation_id}',
                        'required': True,
                        'displayName': attestation_id,
                        'description': section_name,
                        'locale': 'en',
                    }
                )
            )
