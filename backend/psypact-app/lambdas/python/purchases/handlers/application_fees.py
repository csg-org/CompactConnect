"""PsyPACT application fees.

APIT is $200 and TAP is $125. A type listed in ``paymentCompensated`` is omitted.
The amounts are fixed here, not in compact configuration.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal

from cc_common.applicants.application_state import ApplicationType
from common_lambdas.exceptions import CCInvalidRequestException

_FEES = {
    ApplicationType.APIT.value: Decimal('200.00'),
    ApplicationType.TAP.value: Decimal('125.00'),
}
_NAMES = {
    ApplicationType.APIT.value: 'APIT',
    ApplicationType.TAP.value: 'TAP',
}
_DESCRIPTIONS = {
    ApplicationType.APIT.value: 'Authority to Practice Interjurisdictional Telepsychology',
    ApplicationType.TAP.value: 'Temporary Authorization to Practice',
}


@dataclass(frozen=True)
class AuthorizationCharge:
    """The fee still due for one application, after compensated types are removed."""

    amount: Decimal
    paid_types: tuple[str, ...]
    compensated_types: tuple[str, ...]
    line_items: tuple[dict, ...]

    @property
    def requires_card(self) -> bool:
        return self.amount > 0


def _type_value(value) -> str:
    return value.value if hasattr(value, 'value') else str(value)


def application_fee_catalog() -> list[dict]:
    """Fees the configuration endpoint returns. The charge path uses the same table."""
    return [
        {'applicationType': application_type, 'amount': _json_amount(_FEES[application_type])}
        for application_type in (ApplicationType.APIT.value, ApplicationType.TAP.value)
    ]


def _json_amount(amount: Decimal) -> int:
    whole = amount.to_integral_value()
    if amount != whole:
        raise CCInvalidRequestException('Application fees must be whole dollars')
    return int(whole)


def authorization_charge(application: Mapping) -> AuthorizationCharge:
    """Price the application types that are not listed in ``paymentCompensated``."""
    compensated = {_type_value(item) for item in application.get('paymentCompensated') or []}
    paid_types = []
    compensated_types = []
    for application_type in application.get('types') or []:
        type_value = _type_value(application_type)
        if type_value not in _FEES:
            raise CCInvalidRequestException(f'Unsupported application type {type_value}')
        if type_value in compensated:
            compensated_types.append(type_value)
        else:
            paid_types.append(type_value)
    amount = sum((_FEES[type_value] for type_value in paid_types), Decimal('0.00'))
    return AuthorizationCharge(
        amount=amount,
        paid_types=tuple(paid_types),
        compensated_types=tuple(compensated_types),
        line_items=tuple(_line_item(type_value) for type_value in paid_types),
    )


def _line_item(application_type: str) -> dict:
    return {
        'itemId': f'auth:{application_type}',
        'name': _NAMES[application_type],
        'description': _DESCRIPTIONS[application_type],
        'quantity': '1',
        'unitPrice': f'{_FEES[application_type]:.2f}',
    }


def order_description(provider_id: str, application_id: str) -> str:
    """Keep the settlement parser's LICENSEE prefix and add the application id."""
    return f'LICENSEE#{provider_id}#APPLICATION#{application_id}#'


def authorization_payment(charge: AuthorizationCharge, *, paid_at: str, transaction_id: str | None) -> dict:
    """Build the receipt map. A fully compensated fee has no transaction id."""
    payment = {
        'paidAt': paid_at,
        'amount': f'{charge.amount:.2f}',
        'paidTypes': list(charge.paid_types),
        'compensatedTypes': list(charge.compensated_types),
    }
    if transaction_id:
        payment['transactionId'] = transaction_id
    return payment
