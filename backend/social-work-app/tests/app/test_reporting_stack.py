import json
from unittest import TestCase

from aws_cdk.assertions import Template
from aws_cdk.aws_dynamodb import CfnTable
from aws_cdk.aws_events import CfnRule
from aws_cdk.aws_lambda import CfnEventInvokeConfig, CfnFunction
from aws_cdk.aws_s3 import CfnBucket

from tests.app.base import TstAppABC


class TestInvoiceReporting(TstAppABC, TestCase):
    """socw monthly invoice resources."""

    @classmethod
    def get_context(cls):
        with open('cdk.json') as f:
            context = json.load(f)['context']
        with open('cdk.context.sandbox-example.json') as f:
            context.update(json.load(f))

        # Suppresses lambda bundling for tests
        context['aws:cdk:bundling-stacks'] = []
        return context

    def _template(self) -> Template:
        return Template.from_stack(self.app.sandbox_backend_stage.reporting_stack)

    def _reporter(self) -> tuple[str, dict]:
        matches = [
            (logical_id, resource['Properties'])
            for logical_id, resource in self._template().find_resources(CfnFunction.CFN_RESOURCE_TYPE_NAME).items()
            if resource['Properties'].get('Handler') == 'handlers.invoice_reporting.generate_invoice_reports'
        ]
        self.assertEqual(1, len(matches), 'Expected exactly one invoice reporter lambda')
        return matches[0]

    def test_reporter_environment(self):
        variables = self._reporter()[1]['Environment']['Variables']

        self.assertEqual('20', variables['FEE_PER_LICENSE'])
        self.assertEqual('invoiceMonthGSI', variables['INVOICE_MONTH_INDEX_NAME'])
        for name in ('PROVIDER_TABLE_NAME', 'INVOICE_REPORTS_BUCKET_NAME'):
            self.assertIn(name, variables)

    def test_runs_monthly_and_does_not_retry(self):
        logical_id = self._reporter()[0]
        rules = [
            resource['Properties']
            for resource in self._template().find_resources(CfnRule.CFN_RESOURCE_TYPE_NAME).values()
            if logical_id in json.dumps(resource['Properties'].get('Targets', []))
        ]
        self.assertEqual(['cron(0 6 2 * ? *)'], [rule['ScheduleExpression'] for rule in rules])

        retries = [
            resource['Properties']['MaximumRetryAttempts']
            for resource in self._template().find_resources(CfnEventInvokeConfig.CFN_RESOURCE_TYPE_NAME).values()
            if resource['Properties']['FunctionName'].get('Ref') == logical_id
        ]
        self.assertEqual([0], retries)

    def test_provider_table_has_the_invoice_month_index(self):
        template = Template.from_stack(self.app.sandbox_backend_stage.persistent_stack)
        indexes = [
            index['IndexName']
            for table in template.find_resources(CfnTable.CFN_RESOURCE_TYPE_NAME).values()
            for index in table['Properties'].get('GlobalSecondaryIndexes', [])
        ]
        self.assertIn('invoiceMonthGSI', indexes)

    def test_invoice_reports_bucket_is_versioned(self):
        stack = self.app.sandbox_backend_stage.persistent_stack
        logical_id = stack.get_logical_id(stack.invoice_reports_bucket.node.default_child)
        bucket = Template.from_stack(stack).find_resources(CfnBucket.CFN_RESOURCE_TYPE_NAME)[logical_id]

        self.assertEqual('Enabled', bucket['Properties']['VersioningConfiguration']['Status'])
