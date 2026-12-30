"""Generate the monthly socw invoice.

Charges are recorded by license ingest as they happen. This only reports them: it writes one zip with
a CSV per state to S3 and asks the Node email service to attach it.
"""

from __future__ import annotations

import re

from aws_lambda_powertools.utilities.typing import LambdaContext
from boto3.dynamodb.conditions import Key
from cc_common.config import config, logger
from cc_common.exceptions import CCInternalException, CCNotFoundException
from invoice_report import (
    BILLING_MONTH,
    invoice_filename,
    invoice_object_key,
    invoice_zip,
    previous_billing_month,
    run_stamp,
    state_invoice_csv,
)

EMAIL_PATTERN = re.compile(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')


def generate_invoice_reports(event: dict, context: LambdaContext) -> dict:  # noqa: ARG001 unused-argument
    billing_month = _resolve_billing_month(event)
    recipient_email = _resolve_manual_recipient(event)
    generated_at = run_stamp(config.current_standard_datetime)
    fee = _fee_per_license()
    sent = []

    for compact in config.compacts:
        try:
            config.compact_configuration_client.get_compact_configuration(compact)
        except CCNotFoundException as error:
            logger.warning('Compact configuration not found, skipping compact', compact=compact, error=str(error))
            continue

        charges = _query_all(
            config.provider_table,
            IndexName=config.invoice_month_index_name,
            KeyConditionExpression=Key('invoiceMonthGSIPK').eq(f'C#{compact}#INVOICE#{billing_month}'),
        )
        names = _jurisdiction_names(compact)
        # A charge is never left off the invoice because its state has no configuration record
        for charge in charges:
            names.setdefault(charge['jurisdiction'], charge['jurisdiction'].upper())

        entries = []
        for jurisdiction, name in sorted(names.items()):
            state_charges = sorted(
                (charge for charge in charges if charge['jurisdiction'] == jurisdiction),
                key=lambda charge: (charge['familyName'], charge['givenName'], charge['sk']),
            )
            entries.append(
                (invoice_filename(billing_month, name, generated_at), state_invoice_csv(name, state_charges, fee))
            )

        object_key = invoice_object_key(compact, billing_month, generated_at)
        config.s3_client.put_object(
            Bucket=config.invoice_reports_bucket_name,
            Key=object_key,
            Body=invoice_zip(entries),
            ContentType='application/zip',
        )
        try:
            config.email_service_client.send_compact_invoice_email(
                compact=compact,
                report_s3_path=object_key,
                billing_month=billing_month,
                total_billable=len(charges),
                total_owed=fee * len(charges),
                recipient_email=recipient_email,
            )
        except CCInternalException:
            logger.error(
                'Failed to send invoice email after storing the report',
                compact=compact,
                billing_month=billing_month,
                report_s3_path=object_key,
            )
            raise
        logger.info(
            'Sent invoice email',
            compact=compact,
            billing_month=billing_month,
            total_billable=len(charges),
            report_s3_path=object_key,
        )
        sent.append(object_key)

    return {'message': 'Invoice reports sent', 'reportS3Paths': sent}


def _query_all(table, **kwargs) -> list[dict]:
    items = []
    while True:
        response = table.query(**kwargs)
        items.extend(response.get('Items', []))
        last_key = response.get('LastEvaluatedKey')
        if not last_key:
            return items
        kwargs['ExclusiveStartKey'] = last_key


def _jurisdiction_names(compact: str) -> dict[str, str]:
    items = _query_all(
        config.compact_configuration_table,
        KeyConditionExpression=Key('pk').eq(f'{compact}#CONFIGURATION')
        & Key('sk').begins_with(f'{compact}#JURISDICTION#'),
    )
    return {
        item['postalAbbreviation'].lower(): item['jurisdictionName']
        for item in items
        if item.get('postalAbbreviation') and item.get('jurisdictionName')
    }


def _resolve_billing_month(event: dict) -> str:
    billing_month = event.get('billingMonth')
    if billing_month is None:
        return previous_billing_month(config.current_standard_datetime)
    if not BILLING_MONTH.fullmatch(billing_month):
        raise ValueError(f'billingMonth must be YYYY-MM, got {billing_month}')
    return billing_month


def _resolve_manual_recipient(event: dict) -> str | None:
    if event.get('eventType') != 'manual':
        return None
    email = (event.get('recipientEmail') or '').strip()
    if not EMAIL_PATTERN.fullmatch(email):
        raise ValueError(f'Manual invoice runs require a recipientEmail, got {event.get("recipientEmail") or ""}')
    return email


def _fee_per_license() -> int:
    raw = config.fee_per_license
    try:
        return int(raw)
    except (TypeError, ValueError) as error:
        raise ValueError(f'Invalid FEE_PER_LICENSE: {raw}') from error
