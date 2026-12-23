import json
from unittest import TestCase

from aws_cdk.assertions import Match, Template
from aws_cdk.aws_apigateway import CfnResource

from app import CompactConnectApp
from tests.app.base import TstAppABC


class TstSandbox(TstAppABC, TestCase):
    @classmethod
    def get_context(cls):
        with open('cdk.json') as f:
            context = json.load(f)['context']
        with open('cdk.context.sandbox-example.json') as f:
            context.update(json.load(f))

        # Suppresses lambda bundling for tests
        context['aws:cdk:bundling-stacks'] = []

        return context


class TestSandbox(TstSandbox):
    def test_synth_security(self):
        """
        Test infrastructure as deployed in a developer's sandbox
        """
        # Identify any findings from our AwsSolutions rule sets
        self._check_no_backend_stage_annotations(self.app.sandbox_backend_stage)

        # Check resource counts and emit warnings/errors if thresholds are exceeded
        self._check_backend_stage_resource_counts(self.app.sandbox_backend_stage)

    def test_api_stack(self):
        self._inspect_api_stack(self.app.sandbox_backend_stage.api_stack)

        self._inspect_persistent_stack(
            self.app.sandbox_backend_stage.persistent_stack,
            domain_name='app.justin.psypactportal.org',
            allow_local_ui=True,
        )

        self._inspect_provider_users_stack(
            self.app.sandbox_backend_stage.provider_users_stack,
            domain_name='app.justin.psypactportal.org',
            allow_local_ui=True,
        )


class TestSandboxNoDomain(TstSandbox):
    """
    Test infrastructure as deployed in a developer's sandbox:
    In the case where they opt _not_ to set up a hosted zone and domain name for their sandbox,
    we will skip setting up domain names and DNS records for the API and UI.
    """

    @classmethod
    def get_context(cls):
        context = super().get_context()

        # Drop domain name and ui_domain_name_override to ensure we still handle the optional DNS setup
        del context['ssm_context']['environments'][context['environment_name']]['domain_name']
        del context['ssm_context']['environments'][context['environment_name']]['ui_domain_name_override']
        return context

    def test_synth_sandbox_no_domain(self):
        self._check_no_backend_stage_annotations(self.app.sandbox_backend_stage)

        # Check resource counts and emit warnings/errors if thresholds are exceeded
        self._check_backend_stage_resource_counts(self.app.sandbox_backend_stage)

        self._inspect_api_stack(self.app.sandbox_backend_stage.api_stack)

        self._inspect_persistent_stack(self.app.sandbox_backend_stage.persistent_stack, allow_local_ui=True)
        self._inspect_provider_users_stack(self.app.sandbox_backend_stage.provider_users_stack, allow_local_ui=True)


class TestSandboxLocalUiPortOverride(TstSandbox):
    """
    Test infrastructure as deployed in a developer's sandbox
    """

    @classmethod
    def get_context(cls):
        context = super().get_context()

        # Drop domain name and ui_domain_name_override to ensure we still handle the optional DNS setup
        del context['ssm_context']['environments'][context['environment_name']]['domain_name']
        del context['ssm_context']['environments'][context['environment_name']]['ui_domain_name_override']
        context['ssm_context']['environments'][context['environment_name']]['local_ui_port'] = '5432'

        return context

    def test_synth_local_ui_port_override(self):
        self._check_no_backend_stage_annotations(self.app.sandbox_backend_stage)

        # Check resource counts and emit warnings/errors if thresholds are exceeded
        self._check_backend_stage_resource_counts(self.app.sandbox_backend_stage)

        self._inspect_api_stack(self.app.sandbox_backend_stage.api_stack)

        self._inspect_persistent_stack(
            self.app.sandbox_backend_stage.persistent_stack, allow_local_ui=True, local_ui_port='5432'
        )
        self._inspect_provider_users_stack(
            self.app.sandbox_backend_stage.provider_users_stack, allow_local_ui=True, local_ui_port='5432'
        )


class TestSandboxNoUi(TestCase):
    """
    If a developer tries to deploy this app without either a domain name or allowing a local UI, the app
    should fail to synthesize.
    """

    def test_synth_no_ui_raises_value_error(self):
        with open('cdk.json') as f:
            context = json.load(f)['context']
        with open('cdk.context.sandbox-example.json') as f:
            context.update(json.load(f))

        # Suppresses lambda bundling for tests
        context['aws:cdk:bundling-stacks'] = []

        del context['ssm_context']['environments'][context['environment_name']]['domain_name']
        del context['ssm_context']['environments'][context['environment_name']]['ui_domain_name_override']
        del context['ssm_context']['environments'][context['environment_name']]['allow_local_ui']

        with self.assertRaises(ValueError):
            CompactConnectApp(context=context)


class TestSandboxWithoutOpenSearch(TstSandbox):
    """Sandbox context can skip OpenSearch, the staff search API, and the public query route."""

    @classmethod
    def get_context(cls):
        context = super().get_context()
        context['disable_opensearch_deploy'] = True
        return context

    def test_synth_without_opensearch(self):
        stage = self.app.sandbox_backend_stage

        self.assertIsNone(stage.vpc_stack)
        self.assertIsNone(stage.search_persistent_stack)
        self.assertIsNone(stage.search_api_stack)
        self.assertIsNone(stage.ia_source_data_stack)

        persistent_template = Template.from_stack(stage.persistent_stack)
        frontend_config_values = [
            resource['Properties']['Value']
            for resource in persistent_template.find_resources('AWS::SSM::Parameter').values()
            if resource['Properties'].get('Name')
            == '/app/psypact/deployment/persistent-stack/frontend_app_configuration'
        ]
        self.assertEqual(len(frontend_config_values), 1)
        frontend_config_json = ''.join(
            part if isinstance(part, str) else '' for part in frontend_config_values[0]['Fn::Join'][1]
        )
        self.assertIn('"search_api_domain_name": ""', frontend_config_json)

        self._check_no_backend_stage_annotations(stage)
        self._check_backend_stage_resource_counts(stage)
        self._inspect_api_stack(stage.api_stack)

        feature_flag_template = Template.from_stack(stage.feature_flag_stack)
        feature_flag_template.has_resource_properties(
            'AWS::Lambda::Function',
            {
                'Environment': {
                    'Variables': {
                        'COMPACTS': Match.any_value(),
                        'ENVIRONMENT_NAME': 'justin',
                    }
                }
            },
        )

        api_template = Template.from_stack(stage.api_stack)
        public_providers_logical_id = stage.api_stack.get_logical_id(
            stage.api_stack.api.v1_api.public_lookup_api.resource.node.default_child
        )
        public_query_resources = [
            resource
            for resource in api_template.find_resources(CfnResource.CFN_RESOURCE_TYPE_NAME).values()
            if resource['Properties'].get('PathPart') == 'query'
            and resource['Properties'].get('ParentId') == {'Ref': public_providers_logical_id}
        ]
        self.assertEqual(public_query_resources, [])
        api_template.has_resource_properties(
            CfnResource.CFN_RESOURCE_TYPE_NAME,
            {'PathPart': '{providerId}'},
        )
