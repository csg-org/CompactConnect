"""Application payment lambda.

Python 3.12 is required because the Authorize.net SDK is not compatible with 3.13.
The zip is the shared purchases package with this handler on top.
"""

from __future__ import annotations

from aws_cdk import Duration, Stack
from aws_cdk.aws_iam import Effect, PolicyStatement
from aws_cdk.aws_lambda import Runtime
from aws_cdk.aws_secretsmanager import ISecret
from cdk_nag import NagSuppressions
from constructs import Construct

from common_constructs.psypact_python_function import PythonFunction
from stacks import api_lambda_stack as als
from stacks import persistent_stack as ps
from stacks.application_workflow_stack import ApplicationWorkflowStack

from .applications import (
    _application_environment,
    _execution_arn,
    _grant_application_transactions,
    _schedule_arn,
)


class ApplicationPaymentLambdas:
    def __init__(
        self,
        *,
        scope: Construct,
        persistent_stack: ps.PersistentStack,
        application_workflow_stack: ApplicationWorkflowStack,
        compact_payment_processor_secrets: list[ISecret],
        api_lambda_stack: als.ApiLambdaStack,
    ):
        super().__init__()
        stack = Stack.of(scope)
        application_table = persistent_stack.application_table
        transaction_history_table = persistent_stack.transaction_history_table
        self.application_payment_handler = PythonFunction(
            scope,
            'ApplicationPaymentFunction',
            description='Charge an application fee and submit it for staff review',
            runtime=Runtime.PYTHON_3_12,
            lambda_dir='purchases',
            index='post_application_payment.py',
            handler='post_application_payment',
            timeout=Duration.seconds(30),
            memory_size=1024,
            environment={
                **_application_environment(
                    stack,
                    application_table,
                    application_workflow_stack,
                    persistent_stack.provider_users_bucket,
                ),
                'TRANSACTION_HISTORY_TABLE_NAME': transaction_history_table.table_name,
                'COMPACT_CONFIGURATION_TABLE_NAME': persistent_stack.compact_configuration_table.table_name,
            },
            alarm_topic=persistent_stack.alarm_topic,
        )
        NagSuppressions.add_resource_suppressions(
            self.application_payment_handler,
            suppressions=[
                {
                    'id': 'AwsSolutions-L1',
                    'reason': 'Our Authorize.Net dependency is not yet compatible with Python 3.13',
                },
            ],
        )
        application_table.grant_read_write_data(self.application_payment_handler)
        persistent_stack.provider_users_bucket.grant_read(self.application_payment_handler)
        _grant_application_transactions(self.application_payment_handler, application_table)
        transaction_history_table.grant_read_write_data(self.application_payment_handler)
        persistent_stack.compact_configuration_table.grant_read_data(self.application_payment_handler)
        persistent_stack.shared_encryption_key.grant_encrypt_decrypt(self.application_payment_handler)
        self.application_payment_handler.add_to_role_policy(
            PolicyStatement(
                effect=Effect.ALLOW,
                actions=['secretsmanager:GetSecretValue'],
                resources=[f'{secret.secret_arn}-??????' for secret in compact_payment_processor_secrets],
            )
        )
        self.application_payment_handler.add_to_role_policy(
            PolicyStatement(
                effect=Effect.ALLOW,
                actions=['states:StartExecution'],
                resources=[application_workflow_stack.state_machine.state_machine_arn],
            )
        )
        self.application_payment_handler.add_to_role_policy(
            PolicyStatement(
                effect=Effect.ALLOW,
                actions=['states:SendTaskSuccess'],
                resources=['*'],
            )
        )
        self.application_payment_handler.add_to_role_policy(
            PolicyStatement(
                effect=Effect.ALLOW,
                actions=['states:DescribeExecution'],
                resources=[_execution_arn(stack, application_workflow_stack)],
            )
        )
        self.application_payment_handler.add_to_role_policy(
            PolicyStatement(
                effect=Effect.ALLOW,
                actions=['scheduler:CreateSchedule'],
                resources=[_schedule_arn(stack, application_workflow_stack)],
            )
        )
        self.application_payment_handler.add_to_role_policy(
            PolicyStatement(
                effect=Effect.ALLOW,
                actions=['iam:PassRole'],
                resources=[application_workflow_stack.scheduler_role_arn],
                conditions={'StringEquals': {'iam:PassedToService': 'scheduler.amazonaws.com'}},
            )
        )
        NagSuppressions.add_resource_suppressions_by_path(
            stack,
            path=f'{self.application_payment_handler.role.node.path}/DefaultPolicy/Resource',
            suppressions=[
                {
                    'id': 'AwsSolutions-IAM5',
                    'reason': """
                    This policy is scoped to the application table, the provider documents
                    bucket, the transaction history table, the compact configuration table,
                    their encryption key, the payment-processor secrets, this workflow's state
                    machine, and its schedule group. The bucket object ARN ends in a wildcard.
                    SendTaskSuccess does not support a
                    resource-level permission. Secret ARNs end in a generated suffix. The schedule
                    resource name ends in the group wildcard because each application creates its
                    own schedule.
                    """,
                },
            ],
        )
        api_lambda_stack.log_groups.append(self.application_payment_handler.log_group)
