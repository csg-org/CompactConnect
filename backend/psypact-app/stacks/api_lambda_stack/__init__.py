from __future__ import annotations

import json

from aws_cdk.aws_logs import QueryDefinition, QueryString
from aws_cdk.aws_secretsmanager import ISecret, Secret
from common_constructs.ssm_parameter_utility import SSMParameterUtility
from common_constructs.stack import AppStack
from constructs import Construct

from stacks import persistent_stack as ps
from stacks.application_workflow_stack import ApplicationWorkflowStack
from stacks.provider_users import ProviderUsersStack

from .application_payment import ApplicationPaymentLambdas
from .applications import ApplicationsLambdas
from .attestations import AttestationsLambdas
from .compact_configuration_api import CompactConfigurationApiLambdas
from .credentials import CredentialsLambdas
from .feature_flags import FeatureFlagsLambdas
from .provider_management import ProviderManagementLambdas
from .provider_users import ProviderUsersLambdas
from .public_lookup_api import PublicLookupApiLambdas
from .staff_users import StaffUsersLambdas


class ApiLambdaStack(AppStack):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        environment_name: str,
        environment_context: dict,
        persistent_stack: ps.PersistentStack,
        provider_users_stack: ProviderUsersStack,
        application_workflow_stack: ApplicationWorkflowStack,
        **kwargs,
    ) -> None:
        super().__init__(
            scope,
            construct_id,
            environment_name=environment_name,
            environment_context=environment_context,
            **kwargs,
        )

        data_event_bus = SSMParameterUtility.load_data_event_bus_from_ssm_parameter(self)
        compact_payment_processor_secrets = self._get_compact_payment_processor_secrets()

        # Initialize log groups list for QueryDefinition
        self.log_groups = []

        # we only pass the API_BASE_URL env var if the API_DOMAIN_NAME is set
        # this is because the API_BASE_URL is used by the feature flag client to call the flag check endpoint
        if persistent_stack.api_domain_name:
            self.common_env_vars.update({'API_BASE_URL': f'https://{persistent_stack.api_domain_name}'})

        # Feature Flags related API lambdas
        self.feature_flags_lambdas = FeatureFlagsLambdas(
            scope=self,
            persistent_stack=persistent_stack,
        )

        self.attestations_lambdas = AttestationsLambdas(
            scope=self,
            persistent_stack=persistent_stack,
            api_lambda_stack=self,
        )

        # Compact configuration lambdas
        self.compact_configuration_lambdas = CompactConfigurationApiLambdas(
            scope=self,
            persistent_stack=persistent_stack,
            api_lambda_stack=self,
        )

        # Credentials lambdas
        self.credentials_lambdas = CredentialsLambdas(
            scope=self,
            persistent_stack=persistent_stack,
            compact_payment_processor_secrets=compact_payment_processor_secrets,
            api_lambda_stack=self,
        )

        # Provider Users lambdas
        self.provider_users_lambdas = ProviderUsersLambdas(
            scope=self,
            persistent_stack=persistent_stack,
            provider_users_stack=provider_users_stack,
            api_lambda_stack=self,
            data_event_bus=data_event_bus,
        )

        # Provider Management lambdas
        self.provider_management_lambdas = ProviderManagementLambdas(
            scope=self,
            persistent_stack=persistent_stack,
            data_event_bus=data_event_bus,
            api_lambda_stack=self,
        )
        # Public lookup lambdas
        self.public_lookup_lambdas = PublicLookupApiLambdas(
            scope=self,
            persistent_stack=persistent_stack,
            api_lambda_stack=self,
        )

        # The public lookup API routes are not deployed in the beta environment (see
        # api_stack/v1_api/api.py). Removing those routes removes the API stack's cross-stack
        # imports of these lambda ARNs, which would otherwise delete the auto-generated
        # CloudFormation exports created here. CloudFormation refuses to delete an export while
        # another stack still imports it during the same deployment ("deadly embrace"), so we
        # retain the exports explicitly to safely break the relationship.
        # TODO: remove these exports once the API stack no longer imports them in every  # noqa: FIX002
        #  environment.
        self.export_value(self.public_lookup_lambdas.get_provider_handler.function_arn)
        self.export_value(self.public_lookup_lambdas.query_providers_handler.function_arn)
        # The registration route is unwired, so the API stack no longer references this
        # function. The deployed API stack still imports the generated export. Keep it
        # until that import is gone, or CloudFormation rejects the export delete.
        self.export_value(self.provider_users_lambdas.provider_registration_handler.function_arn)

        # Staff user lambdas
        self.staff_users_lambdas = StaffUsersLambdas(
            scope=self,
            persistent_stack=persistent_stack,
            api_lambda_stack=self,
        )

        self.applications_lambdas = ApplicationsLambdas(
            scope=self,
            persistent_stack=persistent_stack,
            application_workflow_stack=application_workflow_stack,
            api_lambda_stack=self,
        )
        self.application_payment_lambdas = ApplicationPaymentLambdas(
            scope=self,
            persistent_stack=persistent_stack,
            application_workflow_stack=application_workflow_stack,
            compact_payment_processor_secrets=compact_payment_processor_secrets,
            api_lambda_stack=self,
        )

        # Create the QueryDefinition after all lambda modules have been initialized and added their log groups
        self._create_runtime_query_definition()

    def _get_compact_payment_processor_secrets(self) -> list[ISecret]:
        """
        For each supported compact in the system, return the secret arn for the payment processor credentials.
        The secret arn follows this pattern:
        compact-connect/env/{environment_name}/compact/{compact_abbr}/credentials/payment-processor


        This is used to scope the permissions granted to the lambda to only the secrets it needs to access.
        """
        environment_name = self.common_env_vars['ENVIRONMENT_NAME']
        compacts = json.loads(self.common_env_vars['COMPACTS'])
        return [
            Secret.from_secret_name_v2(
                self,
                f'{compact}Secret',
                f'compact-connect/env/{environment_name}/compact/{compact}/credentials/payment-processor',
            )
            for compact in compacts
        ]

    def _create_runtime_query_definition(self):
        """Create the QueryDefinition for runtime logs after all lambda modules have been initialized."""
        QueryDefinition(
            self,
            'RuntimeQuery',
            query_definition_name=f'{self.node.id}/Lambdas',
            query_string=QueryString(
                fields=['@timestamp', 'level', 'status', 'message', 'method', 'path', '@message'],
                filter_statements=['level in ["INFO", "WARNING", "ERROR"]'],
                sort='@timestamp desc',
            ),
            log_groups=self.log_groups,
        )
