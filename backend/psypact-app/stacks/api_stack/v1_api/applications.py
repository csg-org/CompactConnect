from __future__ import annotations

from aws_cdk import Duration
from aws_cdk.aws_apigateway import AuthorizationType, LambdaIntegration, MethodResponse, Resource

from common_constructs.cc_api import CCApi
from stacks.api_lambda_stack import ApiLambdaStack

from .api_model import ApiModel


class Applications:
    def __init__(
        self,
        *,
        resource: Resource,
        staff_resource: Resource,
        api_lambda_stack: ApiLambdaStack,
        api_model: ApiModel,
        compact_admin_scopes: list[str],
    ):
        super().__init__()
        self.resource = resource
        self.staff_resource = staff_resource
        self.api: CCApi = resource.api
        self.api_model = api_model
        self.compact_admin_scopes = compact_admin_scopes
        self.handler = api_lambda_stack.applications_lambdas.applicant_applications_handler
        self.staff_handler = api_lambda_stack.applications_lambdas.staff_applications_handler
        self.payment_handler = api_lambda_stack.application_payment_lambdas.application_payment_handler

        # /v1/compacts/{compact}/provider-users/applications/configuration
        self.configuration_resource = self.resource.add_resource('configuration')
        # /v1/compacts/{compact}/provider-users/applications/{applicationId}
        self.application_resource = self.resource.add_resource('{applicationId}')
        # /v1/compacts/{compact}/provider-users/applications/{applicationId}/submit
        self.submit_resource = self.application_resource.add_resource('submit')
        # /v1/compacts/{compact}/provider-users/applications/{applicationId}/resubmit
        self.resubmit_resource = self.application_resource.add_resource('resubmit')
        # /v1/compacts/{compact}/provider-users/applications/{applicationId}/documents
        self.documents_resource = self.application_resource.add_resource('documents')
        self.document_resource = self.documents_resource.add_resource('{documentId}')
        # /v1/compacts/{compact}/provider-users/applications/{applicationId}/payment
        self.payment_resource = self.application_resource.add_resource('payment')

        self._add_create()
        self._add_list()
        self._add_get()
        self._add_patch()
        self._add_documents()
        self._add_submit()
        self._add_resubmit()
        self._add_payment()
        self._add_configuration()
        self._add_staff_routes()

    def _integration(self) -> LambdaIntegration:
        return LambdaIntegration(self.handler, timeout=Duration.seconds(29))

    def _method_options(self, *, query: bool = False) -> dict:
        parameters = {'method.request.header.Authorization': True}
        if query:
            parameters.update(
                {
                    'method.request.querystring.pageSize': False,
                    'method.request.querystring.lastKey': False,
                }
            )
        return {
            'request_validator': self.api.parameter_body_validator,
            'request_parameters': parameters,
            'authorizer': self.api.provider_users_authorizer,
            'integration': self._integration(),
        }

    def _add_create(self) -> None:
        self.resource.add_method(
            'POST',
            request_models={'application/json': self.api_model.post_application_request_model},
            method_responses=[
                MethodResponse(
                    status_code='200',
                    response_models={'application/json': self.api_model.application_response_model},
                ),
                MethodResponse(
                    status_code='202',
                    response_models={'application/json': self.api_model.application_accepted_response_model},
                ),
            ],
            **self._method_options(),
        )

    def _add_list(self) -> None:
        self.resource.add_method(
            'GET',
            method_responses=[
                MethodResponse(
                    status_code='200',
                    response_models={'application/json': self.api_model.application_list_response_model},
                ),
            ],
            **self._method_options(query=True),
        )

    def _add_get(self) -> None:
        self.application_resource.add_method(
            'GET',
            method_responses=[
                MethodResponse(
                    status_code='200',
                    response_models={'application/json': self.api_model.application_response_model},
                ),
            ],
            **self._method_options(),
        )

    def _add_patch(self) -> None:
        self.application_resource.add_method(
            'PATCH',
            request_models={'application/json': self.api_model.patch_application_request_model},
            method_responses=[
                MethodResponse(
                    status_code='200',
                    response_models={'application/json': self.api_model.application_response_model},
                ),
                MethodResponse(
                    status_code='409',
                    response_models={'application/json': self.api_model.message_response_model},
                ),
            ],
            **self._method_options(),
        )

    def _add_documents(self) -> None:
        self.documents_resource.add_method(
            'POST',
            request_models={'application/json': self.api_model.post_application_documents_request_model},
            method_responses=[
                MethodResponse(
                    status_code='200',
                    response_models={'application/json': self.api_model.application_documents_response_model},
                ),
            ],
            **self._method_options(),
        )
        self.document_resource.add_method(
            'DELETE',
            method_responses=[
                MethodResponse(
                    status_code='200',
                    response_models={'application/json': self.api_model.application_response_model},
                ),
            ],
            **self._method_options(),
        )

    def _add_submit(self) -> None:
        self._add_submission(self.submit_resource)

    def _add_resubmit(self) -> None:
        self._add_submission(self.resubmit_resource)

    def _add_payment(self) -> None:
        self.payment_resource.add_method(
            'POST',
            request_models={'application/json': self.api_model.post_application_payment_request_model},
            method_responses=[
                MethodResponse(
                    status_code='200',
                    response_models={'application/json': self.api_model.application_response_model},
                ),
                MethodResponse(
                    status_code='202',
                    response_models={'application/json': self.api_model.application_accepted_response_model},
                ),
            ],
            request_validator=self.api.parameter_body_validator,
            request_parameters={'method.request.header.Authorization': True},
            authorizer=self.api.provider_users_authorizer,
            integration=LambdaIntegration(self.payment_handler, timeout=Duration.seconds(29)),
        )

    def _add_configuration(self) -> None:
        self.configuration_resource.add_method(
            'GET',
            method_responses=[
                MethodResponse(
                    status_code='200',
                    response_models={'application/json': self.api_model.application_configuration_response_model},
                ),
            ],
            request_validator=self.api.parameter_body_validator,
            request_parameters={'method.request.header.Authorization': True},
            authorizer=self.api.provider_users_authorizer,
            integration=LambdaIntegration(self.payment_handler, timeout=Duration.seconds(29)),
        )

    def _add_staff_routes(self) -> None:
        # /v1/compacts/{compact}/staff-users/applications/{applicationId}
        self.staff_application_resource = self.staff_resource.add_resource('{applicationId}')
        self.reviewers_resource = self.staff_application_resource.add_resource('reviewers')
        self.transition_resource = self.staff_application_resource.add_resource('transition')
        self.admin_resource = self.staff_application_resource.add_resource('admin')
        self.admin_status_resource = self.admin_resource.add_resource('status')
        self.reopen_resource = self.staff_application_resource.add_resource('reopen')

        self.staff_application_resource.add_method(
            'GET',
            method_responses=[
                MethodResponse(
                    status_code='200',
                    response_models={'application/json': self.api_model.staff_application_response_model},
                ),
            ],
            **self._staff_options(),
        )
        self.staff_resource.add_method(
            'GET',
            method_responses=[
                MethodResponse(
                    status_code='200',
                    response_models={'application/json': self.api_model.staff_application_list_response_model},
                ),
            ],
            **self._staff_options(query=True),
        )
        self._add_staff_mutation(
            self.reviewers_resource,
            'PUT',
            self.api_model.put_application_reviewers_request_model,
        )
        self.staff_application_resource.add_method(
            'PATCH',
            request_models={'application/json': self.api_model.patch_application_reviews_request_model},
            method_responses=[
                MethodResponse(
                    status_code='200',
                    response_models={'application/json': self.api_model.staff_application_response_model},
                ),
                MethodResponse(
                    status_code='409',
                    response_models={'application/json': self.api_model.message_response_model},
                ),
            ],
            **self._staff_options(),
        )
        self._add_staff_mutation(
            self.transition_resource,
            'POST',
            self.api_model.post_application_transition_request_model,
        )
        self._add_staff_mutation(
            self.admin_status_resource,
            'POST',
            self.api_model.post_application_status_request_model,
        )
        self._add_staff_mutation(
            self.reopen_resource,
            'POST',
            self.api_model.post_application_reopen_request_model,
        )

    def _add_staff_mutation(self, resource: Resource, method: str, request_model) -> None:
        resource.add_method(
            method,
            request_models={'application/json': request_model},
            method_responses=[
                MethodResponse(
                    status_code='200',
                    response_models={'application/json': self.api_model.staff_application_response_model},
                ),
                MethodResponse(
                    status_code='202',
                    response_models={'application/json': self.api_model.application_accepted_response_model},
                ),
                MethodResponse(
                    status_code='409',
                    response_models={'application/json': self.api_model.message_response_model},
                ),
            ],
            **self._staff_options(),
        )

    def _staff_options(self, *, query: bool = False) -> dict:
        parameters = {'method.request.header.Authorization': True}
        if query:
            parameters.update(
                {
                    'method.request.querystring.status': False,
                    'method.request.querystring.mine': False,
                    'method.request.querystring.pageSize': False,
                    'method.request.querystring.lastKey': False,
                }
            )
        return {
            'request_validator': self.api.parameter_body_validator,
            'request_parameters': parameters,
            'authorization_type': AuthorizationType.COGNITO,
            'authorizer': self.api.staff_users_authorizer,
            'authorization_scopes': self.compact_admin_scopes,
            'integration': LambdaIntegration(self.staff_handler, timeout=Duration.seconds(29)),
        }

    def _add_submission(self, resource: Resource) -> None:
        resource.add_method(
            'POST',
            request_models={'application/json': self.api_model.post_application_submission_request_model},
            method_responses=[
                MethodResponse(
                    status_code='200',
                    response_models={'application/json': self.api_model.application_response_model},
                ),
                MethodResponse(
                    status_code='202',
                    response_models={'application/json': self.api_model.application_accepted_response_model},
                ),
            ],
            **self._method_options(),
        )
