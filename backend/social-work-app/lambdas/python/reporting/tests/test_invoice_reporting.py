"""The monthly handler: one email and one zip with a CSV per state."""

import io
import json
import os
import sys
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import MagicMock, patch
from zipfile import ZipFile

import boto3
from moto import mock_aws

REPORTING_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPORTING_ROOT))
sys.path.insert(0, str(REPORTING_ROOT.parent / 'common'))

NOW = datetime.fromisoformat('2026-10-02T06:00:00+00:00')
ENV = {
    'AWS_DEFAULT_REGION': 'us-east-1',
    'DEBUG': 'false',
    'COMPACTS': '["socw"]',
    'JURISDICTIONS': '["ne", "oh"]',
    'LICENSE_TYPES': json.dumps({'socw': [{'name': 'licensed clinical social worker', 'abbreviation': 'lcsw'}]}),
    'PROVIDER_TABLE_NAME': 'provider-table',
    'COMPACT_CONFIGURATION_TABLE_NAME': 'compact-configuration-table',
    'INVOICE_MONTH_INDEX_NAME': 'invoiceMonthGSI',
    'INVOICE_REPORTS_BUCKET_NAME': 'invoice-reports',
    'EMAIL_NOTIFICATION_SERVICE_LAMBDA_NAME': 'email-notification-service-lambda',
    'FEE_PER_LICENSE': '20',
}


def _create_table(name, index=None):
    attributes = ['pk', 'sk']
    kwargs = {}
    if index:
        attributes += [f'{index}PK', f'{index}SK']
        kwargs['GlobalSecondaryIndexes'] = [
            {
                'IndexName': index,
                'KeySchema': [
                    {'AttributeName': f'{index}PK', 'KeyType': 'HASH'},
                    {'AttributeName': f'{index}SK', 'KeyType': 'RANGE'},
                ],
                'Projection': {'ProjectionType': 'ALL'},
            }
        ]
    return boto3.resource('dynamodb').create_table(
        TableName=name,
        AttributeDefinitions=[{'AttributeName': a, 'AttributeType': 'S'} for a in attributes],
        KeySchema=[{'AttributeName': 'pk', 'KeyType': 'HASH'}, {'AttributeName': 'sk', 'KeyType': 'RANGE'}],
        BillingMode='PAY_PER_REQUEST',
        **kwargs,
    )


@mock_aws
class TestGenerateInvoiceReports(unittest.TestCase):
    def setUp(self):
        environment = patch.dict(os.environ, ENV)
        environment.start()
        self.addCleanup(environment.stop)

        import cc_common.config

        cc_common.config.config = cc_common.config._Config()  # noqa: SLF001
        self.config = cc_common.config.config

        self.table = _create_table('provider-table', index='invoiceMonthGSI')
        configuration = _create_table('compact-configuration-table')
        configuration.put_item(
            Item={
                'pk': 'socw#CONFIGURATION',
                'sk': 'socw#CONFIGURATION',
                'type': 'compact',
                'compactAbbr': 'socw',
                'compactName': 'Social Work',
                'compactOperationsTeamEmails': ['operations@example.com'],
                'compactAdverseActionsNotificationEmails': ['adverse@example.com'],
                'licenseeRegistrationEnabled': True,
                'configuredStates': [],
                'dateOfUpdate': '2026-01-01T00:00:00+00:00',
            }
        )
        for postal, name in (('oh', 'Ohio'), ('ne', 'Nebraska')):
            configuration.put_item(
                Item={
                    'pk': 'socw#CONFIGURATION',
                    'sk': f'socw#JURISDICTION#{postal}',
                    'jurisdictionName': name,
                    'postalAbbreviation': postal,
                }
            )
        boto3.client('s3').create_bucket(Bucket='invoice-reports')
        self.email = MagicMock()
        self.config.__dict__['email_service_client'] = self.email

    def _run(self, event):
        from handlers import invoice_reporting

        with (
            patch.object(invoice_reporting, 'config', self.config),
            patch('cc_common.config._Config.current_standard_datetime', NOW),
        ):
            return invoice_reporting.generate_invoice_reports(event, MagicMock())

    def _charge(self, provider_id, jurisdiction, month='2026-09'):
        self.table.put_item(
            Item={
                'pk': f'socw#PROVIDER#{provider_id}',
                'sk': f'socw#PROVIDER#invoice/{jurisdiction}/{month}-10#',
                'type': 'invoiceCharge',
                'compact': 'socw',
                'providerId': provider_id,
                'jurisdiction': jurisdiction,
                'givenName': 'Ada',
                'familyName': 'Lovelace',
                'licenseType': 'licensed clinical social worker',
                'licenseNumber': f'{provider_id}-number',
                'category': 'new',
                'privilegeDate': f'{month}-10',
                'trigger': 'multiStateUpload',
                'paidThrough': '2027-06-30',
                'invoiceMonthGSIPK': f'C#socw#INVOICE#{month}',
                'invoiceMonthGSISK': f'J#{jurisdiction}#PID#{provider_id}',
            }
        )

    def _stored_csvs(self, key):
        body = boto3.client('s3').get_object(Bucket='invoice-reports', Key=key)['Body'].read()
        with ZipFile(io.BytesIO(body)) as archive:
            return {name.split('-invoice-')[0]: archive.read(name).decode() for name in archive.namelist()}

    def test_sends_one_email_with_a_csv_for_every_state(self):
        self._charge('one', 'oh')
        self._charge('two', 'oh')
        self._charge('other-month', 'oh', month='2026-08')

        self._run({'eventType': 'monthly'})

        self.email.send_compact_invoice_email.assert_called_once()
        sent = self.email.send_compact_invoice_email.call_args.kwargs
        self.assertNotIn('license_type', sent)
        self.assertEqual(('2026-09', 2, 40), (sent['billing_month'], sent['total_billable'], sent['total_owed']))
        csvs = self._stored_csvs(sent['report_s3_path'])
        self.assertEqual({'ohio', 'nebraska'}, set(csvs))
        self.assertIn('one-number', csvs['ohio'])
        self.assertNotIn('other-month-number', csvs['ohio'])
        self.assertIn('Total Billable,0', csvs['nebraska'])

    def test_manual_run_sends_the_requested_month_to_one_recipient(self):
        self._charge('one', 'oh', month='2026-07')

        self._run({'eventType': 'manual', 'billingMonth': '2026-07', 'recipientEmail': 'finance@example.com'})

        sent = self.email.send_compact_invoice_email.call_args.kwargs
        self.assertEqual(('finance@example.com', 1), (sent['recipient_email'], sent['total_billable']))
