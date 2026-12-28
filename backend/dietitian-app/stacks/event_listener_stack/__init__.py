from __future__ import annotations

import os

from aws_cdk import Duration
from aws_cdk.aws_events import EventBus
from aws_cdk.aws_secretsmanager import Secret
from cdk_nag import NagSuppressions
from common_constructs.python_function import PythonFunction
from common_constructs.queue_event_listener import QueueEventListener
from common_constructs.ssm_parameter_utility import SSMParameterUtility
from common_constructs.stack import AppStack
from constructs import Construct

from stacks import persistent_stack as ps
from stacks.dietitian_resource_names import (
    DIETITIAN_DATA_EVENT_BUS_ARN_SSM_PARAMETER_NAME,
    DIETITIAN_QUERY_DEFINITION_PREFIX,
)


class EventListenerStack(AppStack):
    """
    This stack defines resources that listen for events from the data event bus and perform downstream processing.

    Note: Unlike the NotificationStack, the resources in this stack are _not_ dependent on the presence of a domain
    name. This is because the resources in this stack are responsible for listening for events from the data event bus
    and performing downstream processing, such as encumbering privileges associated with an encumbered license. The
    resources in this stack cannot use SES, since this stack may be present when there is no domain name configured.
    """

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        environment_name: str,
        persistent_stack: ps.PersistentStack,
        **kwargs,
    ):
        super().__init__(scope, construct_id, environment_name=environment_name, **kwargs)
        data_event_bus = SSMParameterUtility.load_data_event_bus_from_ssm_parameter(
            self, parameter_name=DIETITIAN_DATA_EVENT_BUS_ARN_SSM_PARAMETER_NAME
        )
        # we only pass the API_BASE_URL env var if the API_DOMAIN_NAME is set
        # this is because the API_BASE_URL is used by the feature flag client to call the flag check endpoint
        if persistent_stack.api_domain_name:
            self.common_env_vars.update({'API_BASE_URL': f'https://{persistent_stack.api_domain_name}'})

        self.event_processors = {}
        self._add_license_encumbrance_listener(persistent_stack, data_event_bus)
        self._add_lifting_license_encumbrance_listener(persistent_stack, data_event_bus)
        self._add_license_deactivation_listener(persistent_stack, data_event_bus)
        self._add_cdr_validation_listener(persistent_stack, data_event_bus)

    def _add_license_encumbrance_listener(self, persistent_stack: ps.PersistentStack, data_event_bus: EventBus):
        """Add the license encumbrance listener lambda, queues, and event rules."""
        # Create the Lambda function handler that listens for license encumbrance events
        construct_id_prefix = 'LicenseEncumbranceListener'
        license_encumbrance_listener_handler = PythonFunction(
            self,
            f'{construct_id_prefix}Handler',
            description='License Encumbrance Listener Handler',
            lambda_dir='data-events',
            index=os.path.join('handlers', 'encumbrance_events.py'),
            handler='license_encumbrance_listener',
            timeout=Duration.minutes(2),
            environment={
                'PROVIDER_TABLE_NAME': persistent_stack.provider_table.table_name,
                'EMAIL_NOTIFICATION_SERVICE_LAMBDA_NAME': persistent_stack.email_notification_service_lambda.function_name,  # noqa: E501 line-too-long
                'EVENT_BUS_NAME': data_event_bus.event_bus_name,
                **self.common_env_vars,
            },
            alarm_topic=persistent_stack.alarm_topic,
        )

        # Grant necessary permissions
        persistent_stack.provider_table.grant_read_write_data(license_encumbrance_listener_handler)
        persistent_stack.email_notification_service_lambda.grant_invoke(license_encumbrance_listener_handler)
        data_event_bus.grant_put_events_to(license_encumbrance_listener_handler)

        NagSuppressions.add_resource_suppressions_by_path(
            self,
            f'{license_encumbrance_listener_handler.role.node.path}/DefaultPolicy/Resource',
            suppressions=[
                {
                    'id': 'AwsSolutions-IAM5',
                    'reason': """
                    This policy contains wild-carded actions and resources but they are scoped to the
                    specific actions, KMS key, Table, and Email Service Lambda that this lambda specifically
                    needs access to.
                    """,
                },
            ],
        )

        self.event_processors[construct_id_prefix] = QueueEventListener(
            self,
            construct_id=construct_id_prefix,
            data_event_bus=data_event_bus,
            listener_function=license_encumbrance_listener_handler,
            listener_detail_type='license.encumbrance',
            encryption_key=persistent_stack.shared_encryption_key,
            alarm_topic=persistent_stack.alarm_topic,
            query_definition_name_prefix=DIETITIAN_QUERY_DEFINITION_PREFIX,
            grant_sqs_consume_on_execution_role=True,
        )

    def _add_lifting_license_encumbrance_listener(self, persistent_stack: ps.PersistentStack, data_event_bus: EventBus):
        """Add the lifting license encumbrance listener lambda, queues, and event rules."""
        # Create the Lambda function handler that listens for license encumbrance lifting events
        construct_id_prefix = 'LiftedLicenseEncumbranceListener'
        lifting_license_encumbrance_listener_handler = PythonFunction(
            self,
            f'{construct_id_prefix}Handler',
            description='License Encumbrance Lifted Listener Handler',
            lambda_dir='data-events',
            index=os.path.join('handlers', 'encumbrance_events.py'),
            handler='license_encumbrance_lifted_listener',
            timeout=Duration.minutes(2),
            environment={
                'PROVIDER_TABLE_NAME': persistent_stack.provider_table.table_name,
                'EVENT_BUS_NAME': data_event_bus.event_bus_name,
                **self.common_env_vars,
            },
            alarm_topic=persistent_stack.alarm_topic,
        )

        # Grant necessary permissions
        persistent_stack.provider_table.grant_read_write_data(lifting_license_encumbrance_listener_handler)
        data_event_bus.grant_put_events_to(lifting_license_encumbrance_listener_handler)

        NagSuppressions.add_resource_suppressions_by_path(
            self,
            f'{lifting_license_encumbrance_listener_handler.role.node.path}/DefaultPolicy/Resource',
            suppressions=[
                {
                    'id': 'AwsSolutions-IAM5',
                    'reason': """
                    This policy contains wild-carded actions and resources but they are scoped to the
                    specific actions, KMS key, Table, and Email Service Lambda that this lambda specifically
                    needs access to.
                    """,
                },
            ],
        )

        self.event_processors[construct_id_prefix] = QueueEventListener(
            self,
            construct_id=construct_id_prefix,
            data_event_bus=data_event_bus,
            listener_function=lifting_license_encumbrance_listener_handler,
            listener_detail_type='license.encumbranceLifted',
            encryption_key=persistent_stack.shared_encryption_key,
            alarm_topic=persistent_stack.alarm_topic,
            query_definition_name_prefix=DIETITIAN_QUERY_DEFINITION_PREFIX,
            grant_sqs_consume_on_execution_role=True,
        )

    def _add_license_deactivation_listener(self, persistent_stack: ps.PersistentStack, data_event_bus: EventBus):
        """Add the license deactivation listener lambda, queues, and event rules."""
        # Create the Lambda function handler that listens for license deactivation events
        construct_id_prefix = 'LicenseDeactivationListener'
        license_deactivation_listener_handler = PythonFunction(
            self,
            f'{construct_id_prefix}Handler',
            description='License Deactivation Listener Handler',
            lambda_dir='data-events',
            index=os.path.join('handlers', 'license_deactivation_events.py'),
            handler='license_deactivation_listener',
            timeout=Duration.minutes(2),
            environment={
                'PROVIDER_TABLE_NAME': persistent_stack.provider_table.table_name,
                **self.common_env_vars,
            },
            alarm_topic=persistent_stack.alarm_topic,
        )

        # Grant necessary permissions
        persistent_stack.provider_table.grant_read_write_data(license_deactivation_listener_handler)

        NagSuppressions.add_resource_suppressions_by_path(
            self,
            f'{license_deactivation_listener_handler.role.node.path}/DefaultPolicy/Resource',
            suppressions=[
                {
                    'id': 'AwsSolutions-IAM5',
                    'reason': """
                    This policy contains wild-carded actions and resources but they are scoped to the
                    specific actions, KMS key and Table that this lambda specifically needs access to.
                    """,
                },
            ],
        )

        self.license_deactivation_event_listener = QueueEventListener(
            self,
            construct_id=construct_id_prefix,
            data_event_bus=data_event_bus,
            listener_function=license_deactivation_listener_handler,
            listener_detail_type='license.deactivation',
            encryption_key=persistent_stack.shared_encryption_key,
            alarm_topic=persistent_stack.alarm_topic,
            query_definition_name_prefix=DIETITIAN_QUERY_DEFINITION_PREFIX,
            grant_sqs_consume_on_execution_role=True,
        )

    def _add_cdr_validation_listener(self, persistent_stack: ps.PersistentStack, data_event_bus: EventBus):
        """
        Add the CDR validation listener lambda, queues, and event rules.

        The lambda checks the credential id on uploaded licenses against the external CDR API, and emails the
        uploading state when a license fails validation.

        The listener is deployed in every environment on purpose. If the endpoint or token has not been set up in
        an environment, its alarms fire so the missing setup is noticed rather than validation quietly not running.
        """
        construct_id_prefix = 'CdrValidationListener'
        cdr_validation_handler = PythonFunction(
            self,
            f'{construct_id_prefix}Handler',
            description='CDR credential validation listener handler',
            lambda_dir='data-events',
            index=os.path.join('handlers', 'cdr_validation_events.py'),
            handler='cdr_validation_listener',
            # A lookup request can take up to 3 attempts of 35 seconds each plus backoff, so about 2 minutes, and a
            # batch of 100 events can need several requests one after another. If the lambda is cut off part way,
            # work already done (and emailed) is repeated, so leave room.
            timeout=Duration.minutes(10),
            environment={
                'PROVIDER_TABLE_NAME': persistent_stack.provider_table.table_name,
                'EMAIL_NOTIFICATION_SERVICE_LAMBDA_NAME': persistent_stack.email_notification_service_lambda.function_name,  # noqa: E501 line-too-long
                # The endpoint is environment specific. If it is not configured the lambda cannot validate anything,
                # and its batches fail and alarm.
                'CDR_VALIDATION_ENDPOINT': self.environment_context.get('cdr_validation_endpoint', ''),
                'CDR_VALIDATION_BATCH_SIZE': str(self.environment_context.get('cdr_validation_batch_size', 50)),
                **self.common_env_vars,
            },
            alarm_topic=persistent_stack.alarm_topic,
        )

        persistent_stack.provider_table.grant_read_write_data(cdr_validation_handler)
        persistent_stack.email_notification_service_lambda.grant_invoke(cdr_validation_handler)
        # The token is managed outside of CDK, following the same naming pattern as the payment processor secrets
        cdr_token_secret = Secret.from_secret_name_v2(
            self, 'CdrTokenSecret', f'compact-connect/env/{self.environment_name}/cdr/token'
        )
        cdr_token_secret.grant_read(cdr_validation_handler)

        NagSuppressions.add_resource_suppressions_by_path(
            self,
            f'{cdr_validation_handler.role.node.path}/DefaultPolicy/Resource',
            suppressions=[
                {
                    'id': 'AwsSolutions-IAM5',
                    'reason': """
                    This policy contains wild-carded actions and resources but they are scoped to the
                    specific actions, KMS key, Table, Email Service Lambda and Secret that this lambda specifically
                    needs access to.
                    """,
                },
            ],
        )

        self.event_processors[construct_id_prefix] = QueueEventListener(
            self,
            construct_id=construct_id_prefix,
            data_event_bus=data_event_bus,
            listener_function=cdr_validation_handler,
            listener_detail_type='license.cdrValidationRequested',
            encryption_key=persistent_stack.shared_encryption_key,
            alarm_topic=persistent_stack.alarm_topic,
            query_definition_name_prefix=DIETITIAN_QUERY_DEFINITION_PREFIX,
            grant_sqs_consume_on_execution_role=True,
            # Wait longer and take bigger batches than the other listeners: a batch is looked up with one request per
            # chunk of ids, and one email per state per failure type, so bigger batches mean fewer of each. A bulk
            # upload fans out into many events in a short time.
            batch_size=100,
            max_batching_window=Duration.seconds(60),
            # Alarm on a single dead-lettered message. A missing endpoint or a CDR outage does not raise a lambda error,
            # so this is how it is noticed.
            dlq_count_alarm_threshold=0,
            # AWS recommends at least 6 times the function timeout, so a batch is not handed out again while it is
            # still being processed
            visibility_timeout=Duration.minutes(60),
        )
