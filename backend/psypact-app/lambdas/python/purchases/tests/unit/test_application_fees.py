import os
from decimal import Decimal

os.environ.setdefault('AWS_DEFAULT_REGION', 'us-east-1')
os.environ.setdefault('ALLOWED_ORIGINS', '["https://example.com"]')
os.environ.setdefault('COMPACTS', '["aslp", "octp", "coun", "psypact"]')
os.environ.setdefault('JURISDICTIONS', '["oh"]')
os.environ.setdefault(
    'LICENSE_TYPES',
    '{"psypact": [{"name": "psychologist", "abbreviation": "psy"}]}',
)

from common_lambdas.exceptions import CCInvalidRequestException  # noqa: E402
from handlers.application_fees import (  # noqa: E402
    application_fee_catalog,
    authorization_charge,
    authorization_payment,
    order_description,
)

from tests import TstLambdas  # noqa: E402


class TestApplicationFees(TstLambdas):
    def test_catalog_matches_the_charge_table(self):
        self.assertEqual(
            [
                {'applicationType': 'apit', 'amount': 200},
                {'applicationType': 'tap', 'amount': 125},
            ],
            application_fee_catalog(),
        )
        self.assertEqual(Decimal('200.00'), authorization_charge({'types': ['apit']}).amount)
        self.assertEqual(Decimal('125.00'), authorization_charge({'types': ['tap']}).amount)

    def test_apit_tap_and_both(self):
        apit = authorization_charge({'types': ['apit']})
        tap = authorization_charge({'types': ['tap']})
        both = authorization_charge({'types': ['apit', 'tap']})

        self.assertEqual(Decimal('200.00'), apit.amount)
        self.assertEqual(('apit',), apit.paid_types)
        self.assertEqual('auth:apit', apit.line_items[0]['itemId'])
        self.assertEqual('200.00', apit.line_items[0]['unitPrice'])
        self.assertEqual(Decimal('125.00'), tap.amount)
        self.assertEqual('auth:tap', tap.line_items[0]['itemId'])
        self.assertEqual(Decimal('325.00'), both.amount)
        self.assertEqual(('auth:apit', 'auth:tap'), tuple(item['itemId'] for item in both.line_items))

    def test_compensated_type_is_omitted(self):
        charge = authorization_charge({'types': ['apit', 'tap'], 'paymentCompensated': ['apit']})

        self.assertEqual(Decimal('125.00'), charge.amount)
        self.assertEqual(('tap',), charge.paid_types)
        self.assertEqual(('apit',), charge.compensated_types)
        self.assertTrue(charge.requires_card)

        waived = authorization_charge({'types': ['apit'], 'paymentCompensated': ['apit']})
        self.assertEqual(Decimal('0.00'), waived.amount)
        self.assertFalse(waived.requires_card)
        self.assertEqual((), waived.line_items)
        receipt = authorization_payment(waived, paid_at='2026-06-01T00:00:00+00:00', transaction_id=None)
        self.assertNotIn('transactionId', receipt)
        self.assertEqual('0.00', receipt['amount'])
        self.assertEqual([], receipt['paidTypes'])
        self.assertEqual(['apit'], receipt['compensatedTypes'])

    def test_order_description_keeps_the_licensee_prefix(self):
        self.assertEqual(
            'LICENSEE#provider-1#APPLICATION#app-1#',
            order_description('provider-1', 'app-1'),
        )

    def test_unknown_type_is_rejected(self):
        with self.assertRaises(CCInvalidRequestException):
            authorization_charge({'types': ['other']})
