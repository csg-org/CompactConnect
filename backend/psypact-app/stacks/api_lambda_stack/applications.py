from __future__ import annotations

from aws_cdk import ArnFormat, Duration, Stack
from aws_cdk.aws_iam import Effect, PolicyStatement
from cdk_nag import NagSuppressions
from constructs import Construct

from common_constructs.psypact_python_function import PythonFunction
from stacks import api_lambda_stack as als
from stacks import persistent_stack as ps
from stacks.application_workflow_stack import ApplicationWorkflowStack


class ApplicationsLambdas:
    def __init__(
        self,
        *,
        scope: Construct,
        persistent_stack: ps.PersistentStack,
        application_workflow_stack: ApplicationWorkflowStack,
        api_lambda_stack: als.ApiLambdaStack,
    ):
        super().__init__()
        stack = Stack.of(scope)
        application_table = persistent_stack.application_table
        self.applicant_applications_handler = PythonFunction(
            scope,
            'ApplicantApplicationsFunction',
            description='Practitioner application create, read, section patch, submit, and resubmit',
            index='applicant_applications.py',
            lambda_dir='applicants-lambdas',
            handler='applicant_applications',
            timeout=Duration.seconds(30),
            environment={
                **_application_environment(
                    stack,
                    application_table,
                    application_workflow_stack,
                    persistent_stack.provider_users_bucket,
                ),
                'COMPACT_CONFIGURATION_TABLE_NAME': persistent_stack.compact_configuration_table.table_name,
            },
        )
        application_table.grant_read_write_data(self.applicant_applications_handler)
        persistent_stack.provider_users_bucket.grant_read_write(self.applicant_applications_handler)
        persistent_stack.compact_configuration_table.grant_read_data(self.applicant_applications_handler)
        _grant_application_transactions(self.applicant_applications_handler, application_table)
        persistent_stack.shared_encryption_key.grant_encrypt_decrypt(self.applicant_applications_handler)
        self.applicant_applications_handler.add_to_role_policy(
            PolicyStatement(
                effect=Effect.ALLOW,
                actions=['states:StartExecution'],
                resources=[application_workflow_stack.state_machine.state_machine_arn],
            )
        )
        self.applicant_applications_handler.add_to_role_policy(
            PolicyStatement(
                effect=Effect.ALLOW,
                actions=['states:SendTaskSuccess'],
                resources=['*'],
            )
        )
        # An ambiguous StartExecution is resolved by describing the execution.
        self.applicant_applications_handler.add_to_role_policy(
            PolicyStatement(
                effect=Effect.ALLOW,
                actions=['states:DescribeExecution'],
                resources=[_execution_arn(stack, application_workflow_stack)],
            )
        )
        self.applicant_applications_handler.add_to_role_policy(
            PolicyStatement(
                effect=Effect.ALLOW,
                actions=['scheduler:CreateSchedule'],
                resources=[_schedule_arn(stack, application_workflow_stack)],
            )
        )
        self.applicant_applications_handler.add_to_role_policy(
            PolicyStatement(
                effect=Effect.ALLOW,
                actions=['iam:PassRole'],
                resources=[application_workflow_stack.scheduler_role_arn],
                conditions={'StringEquals': {'iam:PassedToService': 'scheduler.amazonaws.com'}},
            )
        )
        NagSuppressions.add_resource_suppressions_by_path(
            stack,
            path=f'{self.applicant_applications_handler.role.node.path}/DefaultPolicy/Resource',
            suppressions=[
                {
                    'id': 'AwsSolutions-IAM5',
                    'reason': """
                    This policy is scoped to the application table, the provider documents
                    bucket, the compact configuration table it reads for current attestations,
                    its encryption key, this workflow's state machine, and its schedule group.
                    The bucket object ARN ends in a wildcard. SendTaskSuccess does not support a
                    resource-level permission. The schedule resource name ends in the group wildcard
                    because each application creates its own schedule.
                    """,
                },
            ],
        )
        api_lambda_stack.log_groups.append(self.applicant_applications_handler.log_group)

        users_table = persistent_stack.staff_users.user_table
        self.staff_applications_handler = PythonFunction(
            scope,
            'StaffApplicationsFunction',
            description='Compact-admin application list, review, transition, override, and reopen',
            index='staff_applications.py',
            lambda_dir='applicants-lambdas',
            handler='staff_applications',
            timeout=Duration.seconds(30),
            environment={
                **_application_environment(
                    stack,
                    application_table,
                    application_workflow_stack,
                    persistent_stack.provider_users_bucket,
                ),
                'USERS_TABLE_NAME': users_table.table_name,
            },
        )
        application_table.grant_read_write_data(self.staff_applications_handler)
        persistent_stack.provider_users_bucket.grant_read(self.staff_applications_handler)
        _grant_application_transactions(self.staff_applications_handler, application_table)
        users_table.grant_read_data(self.staff_applications_handler)
        persistent_stack.shared_encryption_key.grant_encrypt_decrypt(self.staff_applications_handler)
        self.staff_applications_handler.add_to_role_policy(
            PolicyStatement(
                effect=Effect.ALLOW,
                actions=['states:StartExecution'],
                resources=[application_workflow_stack.state_machine.state_machine_arn],
            )
        )
        self.staff_applications_handler.add_to_role_policy(
            PolicyStatement(
                effect=Effect.ALLOW,
                actions=['states:SendTaskSuccess'],
                resources=['*'],
            )
        )
        execution_arn = _execution_arn(stack, application_workflow_stack)
        self.staff_applications_handler.add_to_role_policy(
            PolicyStatement(
                effect=Effect.ALLOW,
                actions=['states:DescribeExecution', 'states:StopExecution'],
                resources=[execution_arn],
            )
        )
        schedule_arn = _schedule_arn(stack, application_workflow_stack)
        self.staff_applications_handler.add_to_role_policy(
            PolicyStatement(
                effect=Effect.ALLOW,
                actions=['scheduler:CreateSchedule', 'scheduler:DeleteSchedule'],
                resources=[schedule_arn],
            )
        )
        self.staff_applications_handler.add_to_role_policy(
            PolicyStatement(
                effect=Effect.ALLOW,
                actions=['iam:PassRole'],
                resources=[application_workflow_stack.scheduler_role_arn],
                conditions={'StringEquals': {'iam:PassedToService': 'scheduler.amazonaws.com'}},
            )
        )
        NagSuppressions.add_resource_suppressions_by_path(
            stack,
            path=f'{self.staff_applications_handler.role.node.path}/DefaultPolicy/Resource',
            suppressions=[
                {
                    'id': 'AwsSolutions-IAM5',
                    'reason': """
                    This policy is scoped to the application table, the provider documents
                    bucket, the staff users table, their encryption key, this workflow's state
                    machine, and its schedule group. The bucket object ARN ends in a wildcard.
                    SendTaskSuccess does not support a resource-level permission. DescribeExecution
                    and StopExecution use the execution wildcard because each application has its
                    own execution name. The schedule resource name ends in the group wildcard
                    because each application creates its own schedule.
                    """,
                },
            ],
        )
        api_lambda_stack.log_groups.append(self.staff_applications_handler.log_group)


def _grant_application_transactions(handler: PythonFunction, application_table) -> None:
    """Allow the transactional reads and writes the application client uses.

    ``grant_read_write_data`` covers ``Query`` and ``GetItem``. Loading a snapshot
    uses ``TransactGetItems``. Creating and updating an application uses
    ``TransactWriteItems``.
    """
    handler.add_to_role_policy(
        PolicyStatement(
            effect=Effect.ALLOW,
            actions=['dynamodb:TransactGetItems', 'dynamodb:TransactWriteItems'],
            resources=[application_table.table_arn],
        )
    )


def _sandbox_lifetime(stack: Stack) -> dict:
    """Pass a short expiry only when a sandbox context asks for one.

    Test, beta, and prod stacks do not set the sandbox context, so they never
    receive this variable. The runtime also ignores it for those environment names.
    """
    if not stack.node.try_get_context('sandbox'):
        return {}
    lifetime = stack.node.try_get_context('application_workflow_lifetime_seconds')
    if not lifetime:
        return {}
    return {'APPLICATION_WORKFLOW_LIFETIME_SECONDS': str(lifetime)}


def _application_environment(
    stack: Stack,
    application_table,
    workflow: ApplicationWorkflowStack,
    provider_users_bucket,
) -> dict:
    return {
        'APPLICATION_TABLE_NAME': application_table.table_name,
        'APPLICATION_STATUS_GSI_NAME': application_table.status_gsi_name,
        'APPLICATION_ACTOR_GSI_NAME': application_table.actor_gsi_name,
        'APPLICATION_APPLICANT_GSI_NAME': application_table.applicant_gsi_name,
        'APPLICATION_STATE_MACHINE_ARN': workflow.state_machine.state_machine_arn,
        'APPLICATION_SCHEDULE_GROUP_NAME': workflow.schedule_group_name,
        'APPLICATION_EXPIRY_FUNCTION_ARN': workflow.expiry_function.function_arn,
        'APPLICATION_SCHEDULER_ROLE_ARN': workflow.scheduler_role_arn,
        'PROVIDER_USER_BUCKET_NAME': provider_users_bucket.bucket_name,
        **stack.common_env_vars,
        **_sandbox_lifetime(stack),
    }


def _execution_arn(stack: Stack, workflow: ApplicationWorkflowStack) -> str:
    return stack.format_arn(
        service='states',
        resource='execution',
        resource_name=f'{workflow.state_machine.state_machine_name}:*',
        arn_format=ArnFormat.COLON_RESOURCE_NAME,
    )


def _schedule_arn(stack: Stack, workflow: ApplicationWorkflowStack) -> str:
    return stack.format_arn(
        service='scheduler',
        resource='schedule',
        resource_name=f'{workflow.schedule_group_name}/*',
        arn_format=ArnFormat.SLASH_RESOURCE_NAME,
    )
