# ruff: noqa: E501 line-too-long
# For the sake of readability, we don't want to break up environment values into separate lines

import os

from aws_cdk import CfnOutput
from aws_cdk.aws_certificatemanager import Certificate, CertificateValidation
from aws_cdk.aws_cloudfront import (
    AllowedMethods,
    BehaviorOptions,
    CachePolicy,
    Distribution,
    EdgeLambda,
    ErrorResponse,
    LambdaEdgeEventType,
    SecurityPolicyProtocol,
    SSLMethod,
    ViewerProtocolPolicy,
)
from aws_cdk.aws_cloudfront_origins import S3BucketOrigin
from aws_cdk.aws_lambda import Code, Function, Runtime
from aws_cdk.aws_route53 import ARecord, HostedZone, RecordTarget
from aws_cdk.aws_route53_targets import CloudFrontTarget
from aws_cdk.aws_s3 import IBucket
from cdk_nag import NagSuppressions
from common_constructs.access_logs_bucket import AccessLogsBucket
from common_constructs.frontend_app_config_utility import (
    PersistentStackFrontendAppConfigValues,
    ProviderUsersStackFrontendAppConfigValues,
)
from common_constructs.security_profile import SecurityProfile
from common_constructs.stack import AppStack
from common_constructs.webacl import WebACL, WebACLScope
from constructs import Construct

S3_URL_SUFFIX = '.s3.amazonaws.com'


def _ui_domain_aliases(environment_context: dict) -> list[dict]:
    """
    Extra CloudFront names for this distribution.

    Each entry is ``{'domain_name': str, 'hosted_zone_name': str | None}``.
    When ``hosted_zone_name`` is set and that zone is in this account, CDK validates the
    certificate there and creates the alias record. When it is omitted, the name is still
    on the certificate and the distribution, and the validation CNAME is created by hand.
    """
    aliases = []
    for alias in environment_context.get('ui_domain_aliases') or []:
        if isinstance(alias, str):
            aliases.append({'domain_name': alias, 'hosted_zone_name': None})
        else:
            aliases.append(
                {
                    'domain_name': alias['domain_name'],
                    'hosted_zone_name': alias.get('hosted_zone_name'),
                }
            )
    return aliases


def _alias_construct_suffix(domain_name: str) -> str:
    return ''.join(character if character.isalnum() else '' for character in domain_name)


def generate_csp_lambda_code(
    persistent_stack_values: PersistentStackFrontendAppConfigValues,
    persistent_stack_values_cosmetology: PersistentStackFrontendAppConfigValues,
    persistent_stack_values_socialwork: PersistentStackFrontendAppConfigValues,
    persistent_stack_values_psypact: PersistentStackFrontendAppConfigValues,
    persistent_stack_values_dietitian: PersistentStackFrontendAppConfigValues,
    provider_users_stack_values: ProviderUsersStackFrontendAppConfigValues,
    provider_users_stack_values_psypact: ProviderUsersStackFrontendAppConfigValues,
    provider_users_stack_values_dietitian: ProviderUsersStackFrontendAppConfigValues,
) -> str:
    """
    Generate CSP Lambda code with injected configuration values.

    Given that this is a lambda@edge function, we cannot specify environment variables through
    CDK (see https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/lambda-at-edge-function-restrictions.html#lambda-at-edge-restrictions-features)
    Given this limitation, we inject the values into the lambda function code at build time.
    This function reads the template file and replaces placeholders with actual values.

    :param persistent_stack_values: The values from the persistent stack
    :param persistent_stack_values_cosmetology: The values from the cosmetology persistent stack
    :param persistent_stack_values_socialwork: The values from the social work persistent stack
    :param provider_users_stack_values: The values from the provider users stack
    :return: The generated Lambda function code
    """
    template_path = os.path.join('lambdas', 'nodejs', 'cloudfront-csp', 'index.js')

    with open(template_path) as f:
        template = f.read()

    # Replace placeholders with actual values
    replacements = {
        '##WEB_FRONTEND##': persistent_stack_values.ui_domain_name,
        # JCC
        '##DATA_API##': persistent_stack_values.api_domain_name,
        '##SEARCH_API##': persistent_stack_values.search_api_domain_name,
        '##S3_UPLOAD_URL_STATE##': f'{persistent_stack_values.bulk_uploads_bucket_name}{S3_URL_SUFFIX}',
        '##S3_UPLOAD_URL_PROVIDER##': f'{persistent_stack_values.provider_users_bucket_name}{S3_URL_SUFFIX}',
        '##COGNITO_STAFF##': persistent_stack_values.staff_cognito_domain,
        '##COGNITO_PROVIDER##': provider_users_stack_values.provider_cognito_domain,
        # COSMETOLOGY
        '##DATA_API_COSMO##': persistent_stack_values_cosmetology.api_domain_name,
        '##SEARCH_API_COSMO##': persistent_stack_values_cosmetology.search_api_domain_name,
        '##S3_UPLOAD_URL_STATE_COSMO##': f'{persistent_stack_values_cosmetology.bulk_uploads_bucket_name}{S3_URL_SUFFIX}',
        '##COGNITO_STAFF_COSMO##': persistent_stack_values_cosmetology.staff_cognito_domain,
        # SOCIAL WORK
        '##DATA_API_SW##': persistent_stack_values_socialwork.api_domain_name,
        '##SEARCH_API_SW##': persistent_stack_values_socialwork.search_api_domain_name,
        '##S3_UPLOAD_URL_STATE_SW##': f'{persistent_stack_values_socialwork.bulk_uploads_bucket_name}{S3_URL_SUFFIX}',
        '##COGNITO_STAFF_SW##': persistent_stack_values_socialwork.staff_cognito_domain,
        # PSYPACT
        '##DATA_API_PSYPACT##': persistent_stack_values_psypact.api_domain_name,
        '##SEARCH_API_PSYPACT##': persistent_stack_values_psypact.search_api_domain_name,
        '##S3_UPLOAD_URL_STATE_PSYPACT##': f'{persistent_stack_values_psypact.bulk_uploads_bucket_name}{S3_URL_SUFFIX}',
        '##S3_UPLOAD_URL_PROVIDER_PSYPACT##': f'{persistent_stack_values_psypact.provider_users_bucket_name}{S3_URL_SUFFIX}',
        '##COGNITO_STAFF_PSYPACT##': persistent_stack_values_psypact.staff_cognito_domain,
        '##COGNITO_PROVIDER_PSYPACT##': provider_users_stack_values_psypact.provider_cognito_domain,
        # DIETITIANS
        '##DATA_API_DIETITIANS##': persistent_stack_values_dietitian.api_domain_name,
        '##SEARCH_API_DIETITIANS##': persistent_stack_values_dietitian.search_api_domain_name,
        '##S3_UPLOAD_URL_STATE_DIETITIANS##': f'{persistent_stack_values_dietitian.bulk_uploads_bucket_name}{S3_URL_SUFFIX}',
        '##S3_UPLOAD_URL_PROVIDER_DIETITIANS##': f'{persistent_stack_values_dietitian.provider_users_bucket_name}{S3_URL_SUFFIX}',
        '##COGNITO_STAFF_DIETITIANS##': persistent_stack_values_dietitian.staff_cognito_domain,
        '##COGNITO_PROVIDER_DIETITIANS##': provider_users_stack_values_dietitian.provider_cognito_domain,
    }

    for placeholder, value in replacements.items():
        template = template.replace(placeholder, value)

    return template


class UIDistribution(Distribution):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        ui_bucket: IBucket,
        security_profile: SecurityProfile = SecurityProfile.RECOMMENDED,
        access_logs_bucket: AccessLogsBucket,
        persistent_stack_frontend_app_config_values: PersistentStackFrontendAppConfigValues,
        persistent_stack_frontend_app_config_values_cosmetology: PersistentStackFrontendAppConfigValues,
        persistent_stack_frontend_app_config_values_socialwork: PersistentStackFrontendAppConfigValues,
        persistent_stack_frontend_app_config_values_psypact: PersistentStackFrontendAppConfigValues,
        persistent_stack_frontend_app_config_values_dietitian: PersistentStackFrontendAppConfigValues,
        provider_users_stack_frontend_app_config_values: ProviderUsersStackFrontendAppConfigValues,
        provider_users_stack_frontend_app_config_values_psypact: ProviderUsersStackFrontendAppConfigValues,
        provider_users_stack_frontend_app_config_values_dietitian: ProviderUsersStackFrontendAppConfigValues,
    ):
        stack: AppStack = AppStack.of(scope)

        domain_name_kwargs = {}
        ui_domain_name = None
        if stack.hosted_zone is not None:
            ui_domain_name = f'app.{stack.hosted_zone.zone_name}'
            alias_specs = _ui_domain_aliases(stack.environment_context)
            domain_names = [ui_domain_name, *[alias['domain_name'] for alias in alias_specs]]
            validation_zones = {ui_domain_name: stack.hosted_zone}
            alias_zones = []
            imported_alias_zones = {}
            for alias in alias_specs:
                zone_name = alias['hosted_zone_name']
                if not zone_name:
                    CfnOutput(
                        scope,
                        f'UiAliasManualValidation{_alias_construct_suffix(alias["domain_name"])}',
                        value=alias['domain_name'],
                        description=(
                            'Add the ACM DNS validation CNAME for this name in its hosted zone. '
                            'The record name and value are on this certificate in ACM until it is issued. '
                            'Then alias the name to this distribution.'
                        ),
                    )
                    continue
                alias_zone = imported_alias_zones.get(zone_name)
                if alias_zone is None:
                    alias_zone = HostedZone.from_lookup(
                        scope,
                        f'UiAliasZone{_alias_construct_suffix(zone_name)}',
                        domain_name=zone_name,
                    )
                    imported_alias_zones[zone_name] = alias_zone
                validation_zones[alias['domain_name']] = alias_zone
                alias_zones.append((alias['domain_name'], alias_zone))
            certificate_kwargs = {}
            if len(domain_names) > 1:
                certificate_kwargs['subject_alternative_names'] = domain_names[1:]
            domain_name_kwargs = {
                'domain_names': domain_names,
                'certificate': Certificate(
                    scope,
                    'UICert',
                    domain_name=ui_domain_name,
                    validation=CertificateValidation.from_dns_multi_zone(validation_zones)
                    if len(domain_names) > 1
                    else CertificateValidation.from_dns(hosted_zone=stack.hosted_zone),
                    **certificate_kwargs,
                ),
            }
        else:
            alias_zones = []

        web_acl = WebACL(
            scope,
            'DistributionAcl',
            acl_scope=WebACLScope.CLOUDFRONT,
            security_profile=security_profile,
            enable_acl_logging=True,
        )
        NagSuppressions.add_resource_suppressions_by_path(
            stack,
            path=f'{web_acl.node.path}/LogGroup/Resource',
            suppressions=[
                {
                    'id': 'HIPAA.Security-CloudWatchLogGroupEncrypted',
                    'reason': 'This group will contain no PII or PHI and should be accessible by anyone with access'
                    ' to the AWS account for basic operational support visibility. Encrypting is not appropriate here.',
                }
            ],
        )

        # Generate the CSP Lambda code with injected values
        csp_function_code = generate_csp_lambda_code(
            persistent_stack_frontend_app_config_values,
            persistent_stack_frontend_app_config_values_cosmetology,
            persistent_stack_frontend_app_config_values_socialwork,
            persistent_stack_frontend_app_config_values_psypact,
            persistent_stack_frontend_app_config_values_dietitian,
            provider_users_stack_frontend_app_config_values,
            provider_users_stack_frontend_app_config_values_psypact,
            provider_users_stack_frontend_app_config_values_dietitian,
        )

        self.csp_function = Function(
            scope,
            'CSPFunction',
            code=Code.from_inline(csp_function_code),
            runtime=Runtime.NODEJS_24_X,
            handler='index.handler',
        )

        NagSuppressions.add_resource_suppressions_by_path(
            stack,
            f'{self.csp_function.role.node.path}/Resource',
            suppressions=[
                {
                    'id': 'AwsSolutions-IAM4',
                    'appliesTo': [
                        'Policy::arn:<AWS::Partition>:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole'
                    ],
                    'reason': 'This policy enables CloudWatch logging and is appropriate for this lambda',
                }
            ],
        )
        NagSuppressions.add_resource_suppressions(
            self.csp_function,
            suppressions=[
                {
                    'id': 'HIPAA.Security-LambdaDLQ',
                    'reason': 'This lambda is synchronous and would not benefit from a DLQ',
                },
                {
                    'id': 'HIPAA.Security-LambdaInsideVPC',
                    'reason': 'This is a lambda executing at CloudFront edge and has no access to sensitive data.'
                    ' There is no benefit to putting it inside a custom VPC',
                },
            ],
        )

        super().__init__(
            scope,
            construct_id,
            default_root_object='index.html',
            default_behavior=BehaviorOptions(
                # We will re-enable caching for pipelined environments. We just want it disabled for dev
                # for faster refreshes of static content.
                cache_policy=CachePolicy.CACHING_DISABLED,
                origin=S3BucketOrigin.with_origin_access_control(ui_bucket, origin_shield_enabled=False),
                viewer_protocol_policy=ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
                edge_lambdas=[
                    EdgeLambda(
                        event_type=LambdaEdgeEventType.VIEWER_RESPONSE,
                        function_version=self.csp_function.current_version,
                    )
                ],
            ),
            additional_behaviors={
                'service-worker.js': BehaviorOptions(
                    cache_policy=CachePolicy.CACHING_DISABLED,
                    allowed_methods=AllowedMethods.ALLOW_GET_HEAD_OPTIONS,
                    origin=S3BucketOrigin.with_origin_access_control(ui_bucket, origin_shield_enabled=False),
                    viewer_protocol_policy=ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
                )
            },
            minimum_protocol_version=SecurityPolicyProtocol.TLS_V1_2_2021,
            ssl_support_method=SSLMethod.SNI,
            enable_logging=True,
            web_acl_id=web_acl.web_acl_arn,
            log_bucket=access_logs_bucket,
            log_file_prefix=f'_logs/{stack.account}/{stack.region}/{scope.node.path}/{construct_id}/',
            error_responses=[
                ErrorResponse(http_status=404, response_http_status=200, response_page_path='/index.html'),
                ErrorResponse(http_status=403, response_http_status=200, response_page_path='/index.html'),
            ],
            **domain_name_kwargs,
        )

        if persistent_stack_frontend_app_config_values.ui_domain_name is not None:
            self.record = ARecord(
                self,
                'UiARecord',
                zone=stack.hosted_zone,
                record_name=ui_domain_name,
                target=RecordTarget(alias_target=CloudFrontTarget(self)),
            )
            self.base_url = f'https://{ui_domain_name}'
            self.alias_records = [
                ARecord(
                    self,
                    f'UiAliasARecord{_alias_construct_suffix(alias_domain_name)}',
                    zone=alias_zone,
                    record_name=alias_domain_name,
                    target=RecordTarget(alias_target=CloudFrontTarget(self)),
                )
                for alias_domain_name, alias_zone in alias_zones
            ]

        NagSuppressions.add_resource_suppressions(
            self,
            suppressions=[
                {
                    'id': 'AwsSolutions-CFR4',
                    'reason': 'An ACM certificate will be added to this distribution once we have linked '
                    'its domain name',
                }
            ],
        )
        NagSuppressions.add_resource_suppressions(
            self,
            suppressions=[{'id': 'AwsSolutions-CFR1', 'reason': 'Geo restrictions are not desirable at this time'}],
        )
