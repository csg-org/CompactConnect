from aws_cdk import Duration, RemovalPolicy
from aws_cdk.aws_cloudwatch import Alarm
from aws_cdk.aws_cloudwatch_actions import SnsAction
from aws_cdk.aws_cognito import UserPoolEmail
from aws_cdk.aws_iam import Effect, PolicyStatement
from aws_cdk.aws_kms import Key
from aws_cdk.aws_lambda import Runtime
from aws_cdk.aws_logs import QueryDefinition, QueryString
from cdk_nag import NagSuppressions
from common_constructs.access_logs_bucket import AccessLogsBucket
from common_constructs.alarm_topic import AlarmTopic
from common_constructs.frontend_app_config_utility import (
    COGNITO_AUTH_DOMAIN_SUFFIX,
    AppId,
    PersistentStackFrontendAppConfigUtility,
)
from common_constructs.nodejs_function import NodejsFunction
from common_constructs.python_common_layer_versions import PythonCommonLayerVersions
from common_constructs.security_profile import SecurityProfile
from common_constructs.ssm_parameter_utility import SSMParameterUtility
from common_constructs.stack import AppStack
from constructs import Construct

from stacks.backup_infrastructure_stack import BackupInfrastructureStack
from stacks.email_display_name import psypact_email_display_name
from stacks.persistent_stack.application_table import ApplicationTable
from stacks.persistent_stack.bulk_uploads_bucket import BulkUploadsBucket
from stacks.persistent_stack.compact_configuration_table import CompactConfigurationTable
from stacks.persistent_stack.compact_configuration_upload import CompactConfigurationUpload
from stacks.persistent_stack.data_event_table import DataEventTable
from stacks.persistent_stack.event_bus import EventBus
from stacks.persistent_stack.provider_table import ProviderTable
from stacks.persistent_stack.provider_users_bucket import ProviderUsersBucket
from stacks.persistent_stack.rate_limiting_table import RateLimitingTable
from stacks.persistent_stack.ssn_table import SSNTable
from stacks.persistent_stack.staff_users import StaffUsers
from stacks.persistent_stack.transaction_history_table import TransactionHistoryTable
from stacks.persistent_stack.transaction_reports_bucket import TransactionReportsBucket
from stacks.persistent_stack.user_email_notifications import UserEmailNotifications


def alarm_email_addresses(notifications: dict | None) -> list[str]:
    """Return alarm recipients from the compact email list and the operations support address.

    The support address is appended when it is not already in the compact list. Missing
    keys and empty values contribute no recipients, and the original order is kept.
    """
    notifications = notifications or {}
    ordered = []
    seen = set()
    for key in ('email', 'ses_operations_support_email'):
        value = notifications.get(key)
        if value is None:
            continue
        addresses = [value] if isinstance(value, str) else value
        for address in addresses:
            if not address or address in seen:
                continue
            seen.add(address)
            ordered.append(address)
    return ordered


# cdk leverages instance attributes to make resource exports accessible to other stacks
class PersistentStack(AppStack):
    """
    The stack that holds long-lived resources such as license data and other things that should probably never
    be destroyed in production
    """

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        app_name: str,
        environment_name: str,
        environment_context: dict,
        backup_config: dict,
        **kwargs,
    ) -> None:
        super().__init__(
            scope, construct_id, environment_context=environment_context, environment_name=environment_name, **kwargs
        )
        # If we delete this stack, retain the resource (orphan but prevent data loss) or destroy it (clean up)?
        removal_policy = RemovalPolicy.RETAIN if environment_name == 'prod' else RemovalPolicy.DESTROY

        # Keep this first in the stack - it needs to be in place before we build any PythonFunctions
        self.python_common_layer_versions = PythonCommonLayerVersions(
            self,
            'PythonCommonLayerVersions',
            compatible_runtimes=[Runtime.PYTHON_3_12, Runtime.PYTHON_3_14],
            include_shared_python=True,
        )

        self.shared_encryption_key = Key(
            self,
            'SharedEncryptionKey',
            enable_key_rotation=True,
            alias=f'{self.stack_name}-shared-encryption-key',
            removal_policy=removal_policy,
        )

        notifications = environment_context.get('notifications', {})
        self.alarm_topic = AlarmTopic(
            self,
            'AlarmTopic',
            master_key=self.shared_encryption_key,
            email_subscriptions=alarm_email_addresses(notifications),
            slack_subscriptions=notifications.get('slack', []),
        )

        # Check if backups are enabled for this environment
        backup_enabled = environment_context['backup_enabled']

        if backup_enabled:
            # Create backup infrastructure as a nested stack
            self.backup_infrastructure_stack = BackupInfrastructureStack(
                self,
                'BackupInfrastructureStack',
                environment_name=environment_name,
                backup_config=backup_config,
                alarm_topic=self.alarm_topic,
            )
        else:
            self.backup_infrastructure_stack = None

        self.access_logs_bucket = AccessLogsBucket(
            self,
            'AccessLogsBucket',
            removal_policy=removal_policy,
            auto_delete_objects=removal_policy == RemovalPolicy.DESTROY,
        )

        # This resource should not be referenced directly as a cross stack reference, any reference should
        # be made through the SSM parameter
        # IMPORTANT NOTE: changing the name of the event bus will result in a BREAKING CHANGE (ie downtime). If the name
        # must be changed for whatever reason, you must create another event bus and SSM parameter and perform a
        # blue/green cut over to safely migrate consumers to the new event bus before deleting the original one in order
        # to prevent downtime.
        self._data_event_bus = EventBus(self, 'DataEventBus', event_bus_name=f'{environment_name}-dataEventBus')
        # We Store the data event bus name in SSM Parameter Store
        # to avoid issues with cross stack references due to the fact that
        # you can't update a CloudFormation exported value that is being referenced by a resource in another stack.
        self.data_event_bus_arn_ssm_parameter = SSMParameterUtility.set_data_event_bus_arn_ssm_parameter(
            self, self._data_event_bus
        )

        self._add_data_resources(
            removal_policy=removal_policy, backup_infrastructure_stack=self.backup_infrastructure_stack
        )

        self.compact_configuration_upload = CompactConfigurationUpload(
            self,
            'CompactConfigurationUpload',
            table=self.compact_configuration_table,
            master_key=self.shared_encryption_key,
        )

        if self.hosted_zone:
            self.user_email_notifications = UserEmailNotifications(
                self,
                'UserEmailNotifications',
                environment_context=environment_context,
                hosted_zone=self.hosted_zone,
                master_key=self.shared_encryption_key,
            )
            notification_from_email = f'no-reply@{self.hosted_zone.zone_name}'
            user_pool_email_settings = UserPoolEmail.with_ses(
                from_email=notification_from_email,
                from_name=psypact_email_display_name(environment_name),
                ses_verified_domain=self.hosted_zone.zone_name,
                configuration_set_name=self.user_email_notifications.config_set.configuration_set_name,
            )
        else:
            # if domain name is not provided, use the default cognito email settings
            notification_from_email = None
            user_pool_email_settings = UserPoolEmail.with_cognito()

        self._create_email_notification_service()

        security_profile = SecurityProfile[environment_context.get('security_profile', 'RECOMMENDED')]

        self.staff_users = StaffUsers(
            self,
            'StaffUsersGreen',
            app_name=app_name,
            environment_name=environment_name,
            environment_context=environment_context,
            encryption_key=self.shared_encryption_key,
            user_pool_email=user_pool_email_settings,
            notification_from_email=notification_from_email,
            ses_identity_arn=self.user_email_notifications.email_identity.email_identity_arn
            if self.hosted_zone
            else None,
            security_profile=security_profile,
            removal_policy=removal_policy,
            backup_infrastructure_stack=self.backup_infrastructure_stack,
        )

        QueryDefinition(
            self,
            'StaffUserCustomEmails',
            query_definition_name='StaffUserCustomEmails/Lambdas',
            query_string=QueryString(
                fields=['@timestamp', '@log', 'level', 'message', '@message'],
                filter_statements=['level in ["INFO", "WARNING", "ERROR"]'],
                sort='@timestamp desc',
            ),
            log_groups=[
                self.staff_users.custom_message_lambda.log_group,
            ],
        )

        if self.hosted_zone:
            # The SES email identity needs to be created before the user pools
            # so that the domain address will be verified before being referenced
            # by the user pool email settings
            self.staff_users.node.add_dependency(self.user_email_notifications.email_identity)
            self.staff_users.node.add_dependency(self.user_email_notifications.dmarc_record)
            # the verification custom resource needs to be completed before the user pools are created
            # so that the user pools will be created after the SES identity is verified
            self.staff_users.node.add_dependency(self.user_email_notifications.verification_custom_resource)

        # This parameter is used to store the frontend app config values for use in the frontend deployment stack
        self._create_frontend_app_config_parameter()

    def _add_data_resources(
        self, removal_policy: RemovalPolicy, backup_infrastructure_stack: BackupInfrastructureStack | None
    ):
        # Create the ssn related resources before other resources which are dependent on them
        self.ssn_table = SSNTable(
            self,
            'SSNTable',
            removal_policy=removal_policy,
            data_event_bus=self._data_event_bus,
            alarm_topic=self.alarm_topic,
            backup_infrastructure_stack=backup_infrastructure_stack,
            environment_context=self.environment_context,
        )

        self.provider_table = ProviderTable(
            self,
            'ProviderTable',
            encryption_key=self.shared_encryption_key,
            removal_policy=removal_policy,
            backup_infrastructure_stack=backup_infrastructure_stack,
            environment_context=self.environment_context,
        )

        self.application_table = ApplicationTable(
            self,
            'ApplicationTable',
            encryption_key=self.shared_encryption_key,
            removal_policy=removal_policy,
            backup_infrastructure_stack=backup_infrastructure_stack,
            environment_context=self.environment_context,
        )

        # ApiLambdaStack and StateAPIStack still import this bucket. CloudFormation updates this stack
        # before those stacks, and it will not delete an export another stack still imports.
        self.bulk_uploads_bucket = BulkUploadsBucket(
            self,
            'BulkUploadsBucket',
            access_logs_bucket=self.access_logs_bucket,
            # Note that we're using the ssn key here, which has a much more restrictive policy.
            # The messages in this bucket include SSN, so we want it just as locked down as our
            # permanent storage of SSN data.
            bucket_encryption_key=self.ssn_table.key,
            removal_policy=removal_policy,
            auto_delete_objects=removal_policy == RemovalPolicy.DESTROY,
        )

        self.transaction_reports_bucket = TransactionReportsBucket(
            self,
            'TransactionReportsBucket',
            access_logs_bucket=self.access_logs_bucket,
            encryption_key=self.shared_encryption_key,
            removal_policy=removal_policy,
        )

        self.rate_limiting_table = RateLimitingTable(
            self,
            'RateLimitingTable',
            encryption_key=self.shared_encryption_key,
            removal_policy=removal_policy,
        )

        # Upload lambdas in ApiLambdaStack and StateAPIStack still use this role, including Query on the
        # license number index when a row omits the SSN.
        self.ssn_table.license_upload_role.add_to_policy(
            PolicyStatement(
                effect=Effect.ALLOW,
                actions=['dynamodb:Query'],
                resources=[f'{self.provider_table.table_arn}/index/{self.provider_table.license_number_gsi_name}'],
            )
        )
        self.shared_encryption_key.grant_decrypt(self.ssn_table.license_upload_role)
        self._data_event_bus.grant_put_events_to(self.ssn_table.license_upload_role)

        # The api query role needs access to the provider table to associate a provider with
        # its jurisdictions, so it can make authorization decisions for the requester.
        self.provider_table.grant_read_data(self.ssn_table.api_query_role)
        NagSuppressions.add_resource_suppressions_by_path(
            self,
            f'{self.ssn_table.api_query_role.node.path}/DefaultPolicy/Resource',
            suppressions=[
                {
                    'id': 'AwsSolutions-IAM5',
                    'reason': """This policy contains wild-carded actions and resources but they are scoped to the
                              specific actions, Table, and KMS Key that this lambda specifically needs access to.
                              """,
                },
            ],
        )

        self.data_event_table = DataEventTable(
            scope=self,
            construct_id='DataEventTable',
            encryption_key=self.shared_encryption_key,
            event_bus=self._data_event_bus,
            alarm_topic=self.alarm_topic,
            removal_policy=removal_policy,
            backup_infrastructure_stack=backup_infrastructure_stack,
            environment_context=self.environment_context,
        )

        self.compact_configuration_table = CompactConfigurationTable(
            scope=self,
            construct_id='CompactConfigurationTable',
            encryption_key=self.shared_encryption_key,
            removal_policy=removal_policy,
            backup_infrastructure_stack=backup_infrastructure_stack,
            environment_context=self.environment_context,
        )

        self.transaction_history_table = TransactionHistoryTable(
            scope=self,
            construct_id='TransactionHistoryTable',
            encryption_key=self.shared_encryption_key,
            removal_policy=removal_policy,
            backup_infrastructure_stack=backup_infrastructure_stack,
            environment_context=self.environment_context,
        )

        # bucket for holding documentation for providers
        self.provider_users_bucket = ProviderUsersBucket(
            self,
            'ProviderUsersBucket',
            access_logs_bucket=self.access_logs_bucket,
            encryption_key=self.shared_encryption_key,
            provider_table=self.provider_table,
            removal_policy=removal_policy,
            backup_infrastructure_stack=backup_infrastructure_stack,
            environment_context=self.environment_context,
        )
        self._retain_license_upload_exports()

    def _retain_license_upload_exports(self) -> None:
        """Keep CloudFormation exports that later stacks still import.

        PersistentStack deploys before ApiLambdaStack. StateAPIStack is no longer in the pipeline, so this
        deploy cannot update it. Deleting these exports while either stack still imports them cancels the
        update. ApiLambdaStack drops its imports in this deploy; these exports have to stay until
        StateAPIStack is deleted.
        """
        bucket = self.bulk_uploads_bucket
        self.export_value(bucket.bucket_name)
        self.export_value(bucket.bucket_arn)
        self.export_value(self.ssn_table.license_upload_role.role_arn)
        # GetProviderSSNHandler was the only other stack that used this role. PersistentStack
        # updates first, and the deployed ApiLambdaStack still imports the role twice:
        # a Ref on the function, and a GetAtt of the ARN on its policies.
        self.export_value(self.ssn_table.api_query_role.node.default_child.ref)
        self.export_value(self.ssn_table.api_query_role.role_arn)
        queue = self.ssn_table.preprocessor_queue.queue
        self.export_value(queue.queue_url)
        self.export_value(queue.queue_arn)

    def _create_email_notification_service(self) -> None:
        """This lambda is intended to be a general purpose email notification service.

        It can be invoked directly to send an email if the lambda is deployed in an environment that has a domain name.
        If the lambda is deployed in an environment that does not have a domain name, it will perform a no-op as there
        is no FROM address to use.
        """
        # If there is no hosted zone, we don't have a domain name to send from
        # so we'll use a placeholder value which will cause the lambda to perform a no-op
        from_address = 'NONE'
        if self.hosted_zone:
            from_address = f'noreply@{self.user_email_notifications.email_identity.email_identity_name}'

        self.email_notification_service_lambda = NodejsFunction(
            self,
            'EmailNotificationService',
            description='Generic email notification service',
            lambda_dir='email-notification-service',
            handler='sendEmail',
            timeout=Duration.minutes(5),
            memory_size=1024,
            environment={
                'FROM_ADDRESS': from_address,
                'FROM_DISPLAY_NAME': psypact_email_display_name(self.environment_name),
                'COMPACT_CONFIGURATION_TABLE_NAME': self.compact_configuration_table.table_name,
                'TRANSACTION_REPORTS_BUCKET_NAME': self.transaction_reports_bucket.bucket_name,
                'UI_BASE_PATH_URL': self.get_ui_base_path_url(),
                **self.common_env_vars,
            },
        )
        self.email_notification_service_failure_alarm = Alarm(
            self,
            'EmailNotificationServiceFailureAlarm',
            metric=self.email_notification_service_lambda.metric_errors(),
            evaluation_periods=1,
            threshold=1,
            alarm_description='Email notification service has failed to send an email.',
        )
        self.email_notification_service_failure_alarm.add_alarm_action(SnsAction(self.alarm_topic))

        # Grant permissions to read compact configurations
        self.compact_configuration_table.grant_read_data(self.email_notification_service_lambda)
        # Grant permissions to get report files for emailing reports
        self.transaction_reports_bucket.grant_read(self.email_notification_service_lambda)
        # if there is no domain name, we can't set up SES permissions
        # in this case the lambda will perform a no-op when invoked.
        if self.hosted_zone:
            self.setup_ses_permissions_for_lambda(self.email_notification_service_lambda)

        NagSuppressions.add_resource_suppressions_by_path(
            self,
            f'{self.email_notification_service_lambda.role.node.path}/DefaultPolicy/Resource',
            suppressions=[
                {
                    'id': 'AwsSolutions-IAM5',
                    'reason': """
                              This policy contains wild-carded actions and resources but they are scoped to the
                              specific actions, reporting Bucket, Table, and Email Identity that this lambda
                              specifically needs access to.
                              """,
                },
            ],
        )

    def setup_ses_permissions_for_lambda(self, lambda_function: NodejsFunction):
        """Used to allow a lambda to send emails using the user email notification SES identity."""
        ses_resources = [
            self.user_email_notifications.email_identity.email_identity_arn,
            self.format_arn(
                partition=self.partition,
                service='ses',
                region=self.region,
                account=self.account,
                resource='configuration-set',
                resource_name=self.user_email_notifications.config_set.configuration_set_name,
            ),
        ]

        # We'll assume that, if it is a sandbox environment, they're in the Simple Email Service (SES) sandbox
        if self.node.try_get_context('sandbox'):
            # SES Sandboxed accounts require that the sending principal also be explicitly granted permission to send
            # emails to the SES identity they configured for testing. Because we don't know that identity in advance,
            # we'll have to allow the principal to use any SES identity configured in the account.
            # arn:aws:ses:{region}:{account}:identity/*
            ses_resources.append(
                self.format_arn(
                    partition=self.partition,
                    service='ses',
                    region=self.region,
                    account=self.account,
                    resource='identity',
                    resource_name='*',
                ),
            )

        # Keep the previous display names for this deploy so a function still running the old code is not denied.
        # TODO: Remove "Compact Connect" and "CompactConnect" once this code is the only sender.  # noqa: FIX002, E501
        display_names = ('Compact Connect', 'CompactConnect', psypact_email_display_name(self.environment_name))
        for display_name in display_names:
            lambda_function.role.add_to_principal_policy(
                PolicyStatement(
                    actions=['ses:SendEmail', 'ses:SendRawEmail'],
                    resources=ses_resources,
                    effect=Effect.ALLOW,
                    conditions={
                        # To mitigate the pretty open resources section for sandbox environments, we'll restrict the
                        # use of this action by specifying what From address and display name the principal must use.
                        'StringEquals': {
                            'ses:FromAddress': f'noreply@{self.user_email_notifications.email_identity.email_identity_name}',  # noqa: E501 line too long
                            'ses:FromDisplayName': display_name,
                        }
                    },
                )
            )

    def get_ui_base_path_url(self) -> str:
        """Returns the base URL for the UI."""
        if self.ui_domain_name is not None:
            return f'https://{self.ui_domain_name}'

        # default to csg test environment
        return 'https://app.test.compactconnect.org'

    def get_list_of_compact_abbreviations(self) -> list[str]:
        """
        Get the list of all compact abbreviations for compacts configured in the cdk.json file
        """
        return self.node.get_context('compacts')

    def get_list_of_active_jurisdictions_for_compact_environment(self, compact: str) -> list[str]:
        """
        Get the list of jurisdiction postal abbreviations which are active within a compact.

        This reads the active_compact_member_jurisdictions from the context in cdk.json and returns
        the list of jurisdiction postal abbreviations for the specified compact.

        For sandbox environments, it will use sandbox_active_compact_member_jurisdictions. This is because
        We have more than 25 active jurisdictions, but Cognito has a default limit of 25 resource servers per user pool,
        and we need to create a resource server for each active jurisdiction.
        We set the number of active jurisdictions to less than 25 in the sandbox environment so developers don't have
        to request a quota increase in order to deploy the sandbox environment.
        """
        # Check if this is a sandbox environment
        is_sandbox = self.node.try_get_context('sandbox')

        if is_sandbox:
            # Try to get sandbox-specific configuration
            active_member_jurisdictions = self.node.get_context('sandbox_active_compact_member_jurisdictions')
        else:
            # Use regular configuration for non-sandbox environments
            active_member_jurisdictions = self.node.get_context('active_compact_member_jurisdictions')

        if not active_member_jurisdictions:
            raise ValueError(
                f'No active member jurisdictions found in context for compact {compact}. '
                'If this is a sandbox environment, make sure to set the '
                'sandbox_active_compact_member_jurisdictions context variable in your cdk.context.json file.'
            )

        # Get the jurisdictions for the specified compact and ensure all are lowercase
        jurisdictions = active_member_jurisdictions[compact]
        return [j.lower() for j in jurisdictions]

    def _create_frontend_app_config_parameter(self):
        """
        Creates and stores UI application configuration in SSM Parameter Store for use in the UI stack and
        frontend deployment stack.

        NOTE:: These parameters represent Frontend dependencies on the backend app. If any values are changed
            or new parameters are introduced, be sure to explicitly plan the deploy sequencing between back- and
            front-ends so that these dependencies are properly resolved.
        """
        # Create and store UI application configuration in SSM Parameter Store for use in the UI stack
        frontend_app_config = PersistentStackFrontendAppConfigUtility(app_id=AppId.PSYPACT)

        # Add staff user pool Cognito configuration
        auth_domain_name = ''
        if self.hosted_zone:
            auth_domain_name = self.staff_users.app_client_custom_domain.domain_name
        else:
            auth_domain_name = f'{self.staff_users.default_user_pool_domain.domain_name}{COGNITO_AUTH_DOMAIN_SUFFIX}'

        frontend_app_config.set_staff_cognito_values(
            domain_name=auth_domain_name,
            client_id=self.staff_users.ui_client.user_pool_client_id,
        )

        # Add UI and API domain names
        search_api_domain_name = self.search_api_domain_name
        if self.node.try_get_context('disable_opensearch_deploy') is True:
            search_api_domain_name = ''
        frontend_app_config.set_domain_names(
            ui_domain_name=self.ui_domain_name,
            api_domain_name=self.api_domain_name,
            search_api_domain_name=search_api_domain_name,
        )

        # Add bucket names needed for CSP Lambda
        frontend_app_config.set_license_bulk_uploads_bucket_name(bucket_name=self.bulk_uploads_bucket.bucket_name)
        frontend_app_config.set_provider_users_bucket_name(bucket_name=self.provider_users_bucket.bucket_name)

        # Generate the SSM parameter
        self.frontend_app_config_parameter = frontend_app_config.generate_ssm_parameter(
            self, 'FrontendAppConfigParameter'
        )
