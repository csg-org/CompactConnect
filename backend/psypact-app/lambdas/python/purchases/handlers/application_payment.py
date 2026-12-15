"""Charge an application fee, store the receipt, then submit for staff review."""

import json
import logging
from uuid import uuid4

from cc_common.applicants.application_state import Caller, StateName, WorkflowAction
from cc_common.applicants.schema.api import ApplicationPaymentRequestSchema, assemble_application_response
from cc_common.psypact_api_handler import api_handler_psypact
from cc_common.utils import get_provider_user_attributes_from_authorizer_claims
from common_lambdas import config as config_module
from common_lambdas.exceptions import (
    CCAccessDeniedException,
    CCFailedTransactionException,
    CCInvalidRequestException,
    CCNotFoundException,
)
from marshmallow import ValidationError
from purchase_client import PurchaseClient

from handlers.application_fees import authorization_charge, authorization_payment, order_description

logger = logging.getLogger(__name__)


def _config():
    return config_module.config


def _body(event) -> dict:
    raw = event.get('body')
    if raw is None or raw == '':
        return {}
    if isinstance(raw, dict):
        return raw
    loaded = json.loads(raw)
    if not isinstance(loaded, dict):
        raise CCInvalidRequestException('Request body must be an object')
    return loaded


def _load(event) -> dict:
    try:
        return ApplicationPaymentRequestSchema().load(_body(event))
    except ValidationError as error:
        raise CCInvalidRequestException(json.dumps(error.messages)) from error


def _path(event, name: str) -> str:
    value = (event.get('pathParameters') or {}).get(name)
    if not value:
        raise CCInvalidRequestException(f'Missing {name}')
    return value


def _caller_ids(event) -> tuple[str, str]:
    claim_compact, provider_id = get_provider_user_attributes_from_authorizer_claims(event)
    compact = _path(event, 'compact')
    if claim_compact != compact:
        raise CCAccessDeniedException('Forbidden access attempt!')
    return compact, provider_id


def _caller(event, provider_id: str) -> Caller:
    sub = (event.get('requestContext') or {}).get('authorizer', {}).get('claims', {}).get('sub')
    if not sub:
        raise CCInvalidRequestException('Missing required user profile attribute')
    return Caller(sub=sub, scopes=set(), provider_id=provider_id)


def _require_owner(compact: str, application_id: str, provider_id: str) -> dict:
    application = _config().application_client.get_application(compact, application_id)
    if application is None:
        raise CCNotFoundException('Application not found')
    if application.get('providerId') != provider_id:
        raise CCAccessDeniedException('Forbidden access attempt!')
    return application


def _public(compact: str, application_id: str) -> dict:
    snapshot = _config().application_client.get_snapshot(compact, application_id)
    section_items = [item for item in snapshot.sections.values() if item]
    return assemble_application_response(
        snapshot.application,
        section_items,
        attestations=snapshot.attestations,
    )


def _outcome(compact: str, application_id: str, result) -> dict:
    if not result.pending:
        return _public(compact, application_id)
    body = {'id': application_id, 'pending': True}
    if result.expected_status is not None:
        body['expectedStatus'] = result.expected_status
    if result.request_id:
        body['requestId'] = result.request_id
    return body


def _submit(compact: str, application_id: str, caller: Caller, request_id: str) -> dict:
    result = _config().application_transition_service.submit_or_transition(
        compact,
        application_id,
        caller,
        WorkflowAction.SUBMIT,
        request_id,
    )
    return _outcome(compact, application_id, result)


def _void_charge(purchases: PurchaseClient, compact: str, transaction_id: str) -> None:
    try:
        purchases.void_privilege_purchase_transaction(compact, {'transactionId': transaction_id})
    except Exception:
        logger.exception('Failed to void application charge %s', transaction_id)


def _charge(compact: str, application: dict, charge, order_information: dict) -> tuple[PurchaseClient, str]:
    provider_id = application['providerId']
    application_id = application['applicationId']
    purchases = PurchaseClient()
    try:
        processed = purchases.process_prepared_charge(
            compact,
            order_information,
            f'{charge.amount:.2f}',
            list(charge.line_items),
            order_description(provider_id, application_id),
        )
    except CCFailedTransactionException as error:
        raise CCInvalidRequestException(error.message) from error
    transaction_id = str(processed['transactionId'])
    _config().transaction_client.store_unsettled_transaction(
        compact=compact,
        transaction_id=transaction_id,
        transaction_date=processed['submitTimeUTC'],
        licensee_id=provider_id,
        application_id=application_id,
    )
    return purchases, transaction_id


@api_handler_psypact
def post_application_payment(event, context):
    """Charge the fee when one is due, store the receipt, and submit the application."""
    del context
    compact, provider_id = _caller_ids(event)
    application_id = _path(event, 'applicationId')
    application = _require_owner(compact, application_id, provider_id)
    caller = _caller(event, provider_id)
    if application.get('stateName') != StateName.STARTED.value:
        raise CCInvalidRequestException('Application payment is only accepted while the application is started')
    loaded = _load(event)
    request_id = loaded.get('requestId') or str(uuid4())
    if application.get('authorizationPayment'):
        return _submit(compact, application_id, caller, request_id)

    charge = authorization_charge(application)
    purchases = None
    transaction_id = None
    if charge.requires_card:
        order_information = loaded.get('orderInformation')
        if not order_information:
            raise CCInvalidRequestException('Card information is required when an application fee is due')
        purchases, transaction_id = _charge(compact, application, charge, order_information)
    payment = authorization_payment(
        charge,
        paid_at=_config().current_standard_datetime.isoformat(),
        transaction_id=transaction_id,
    )
    try:
        _config().application_client.record_authorization_payment(compact, application_id, payment)
    except Exception:
        if purchases is not None and transaction_id is not None:
            _void_charge(purchases, compact, transaction_id)
        raise
    return _submit(compact, application_id, caller, request_id)
