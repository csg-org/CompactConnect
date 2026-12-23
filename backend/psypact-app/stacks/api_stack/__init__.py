from __future__ import annotations

from common_constructs.security_profile import SecurityProfile
from common_constructs.stack import AppStack
from constructs import Construct

from stacks import persistent_stack as ps
from stacks import search_persistent_stack as sps
from stacks.api_lambda_stack import ApiLambdaStack
from stacks.provider_users import ProviderUsersStack

from .api import LicenseApi


class ApiStack(AppStack):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        environment_name: str,
        environment_context: dict,
        persistent_stack: ps.PersistentStack,
        provider_users_stack: ProviderUsersStack,
        api_lambda_stack: ApiLambdaStack,
        search_persistent_stack: sps.SearchPersistentStack | None,
        **kwargs,
    ):
        super().__init__(
            scope, construct_id, environment_context=environment_context, environment_name=environment_name, **kwargs
        )

        security_profile = SecurityProfile[environment_context.get('security_profile', 'RECOMMENDED')]

        self.api = LicenseApi(
            self,
            'LicenseApi',
            environment_name=environment_name,
            security_profile=security_profile,
            persistent_stack=persistent_stack,
            provider_users_stack=provider_users_stack,
            api_lambda_stack=api_lambda_stack,
            search_persistent_stack=search_persistent_stack,
            domain_name=self.api_domain_name,
        )
