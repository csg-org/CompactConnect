"""The socw billing rule.

Contract: billable_charges(license_records, billing_records, as_of) returns at most one charge per
state, each a dict with jurisdiction, licenseType, category ('new' or 'renewal') and paidThrough.
"""

from datetime import date

from tests import TstLambdas

LCSW = 'licensed clinical social worker'
LMSW = 'licensed master social worker'
AS_OF = date(2026, 9, 15)
EXPIRES = date(2027, 6, 30)


def _license(scope, *, jurisdiction='oh', license_type=LCSW, expires=EXPIRES, issued=date(2020, 1, 1), **extra):
    return {
        'jurisdiction': jurisdiction,
        'licenseType': license_type,
        'licenseScope': scope,
        'jurisdictionUploadedCompactEligibility': 'eligible',
        'jurisdictionUploadedLicenseStatus': 'active',
        'dateOfIssuance': issued,
        'dateOfExpiration': expires,
        **extra,
    }


def _pair(**kwargs):
    return [_license('single-state', **kwargs), _license('multi-state', **kwargs)]


def _paid(*, jurisdiction='oh', license_type=LCSW, paid_through=EXPIRES):
    return {'jurisdiction': jurisdiction, 'licenseType': license_type, 'paidThrough': paid_through}


class TestBillableCharges(TstLambdas):
    def _charges(self, licenses, billed=(), as_of=AS_OF, previous=()):
        from cc_common.data_model.invoice_billing import billable_charges

        return billable_charges(licenses, list(billed), as_of, list(previous))

    def test_qualified_pair_is_a_new_charge(self):
        self.assertEqual(
            [{'jurisdiction': 'oh', 'licenseType': LCSW, 'category': 'new', 'paidThrough': EXPIRES}],
            self._charges(_pair()),
        )

    def test_one_license_of_the_pair_is_not_billed(self):
        for scope in ('single-state', 'multi-state'):
            with self.subTest(scope):
                self.assertEqual([], self._charges([_license(scope)]))

    def test_licenses_of_different_types_do_not_form_a_pair(self):
        licenses = [_license('single-state', license_type=LMSW), _license('multi-state')]
        self.assertEqual([], self._charges(licenses))

    def test_either_license_being_unqualified_blocks_the_charge(self):
        blockers = {
            'ineligible': {'jurisdictionUploadedCompactEligibility': 'ineligible'},
            'inactive': {'jurisdictionUploadedLicenseStatus': 'inactive'},
            'expired': {'dateOfExpiration': date(2026, 9, 14)},
        }
        for scope_index, scope in enumerate(('single-state', 'multi-state')):
            for name, change in blockers.items():
                with self.subTest(f'{scope} {name}'):
                    licenses = _pair()
                    licenses[scope_index].update(change)
                    self.assertEqual([], self._charges(licenses))

    def test_encumbrance_is_ignored(self):
        licenses = _pair(encumberedStatus='encumbered')
        self.assertEqual(1, len(self._charges(licenses)))

    def test_second_license_type_in_the_same_state_is_free(self):
        licenses = _pair() + _pair(license_type=LMSW)
        self.assertEqual(1, len(self._charges(licenses)))
        self.assertEqual([], self._charges(licenses, [_paid()]))

    def test_license_types_with_different_home_states_bill_both(self):
        charges = self._charges(_pair() + _pair(jurisdiction='ne', license_type=LMSW))
        self.assertEqual({'oh', 'ne'}, {charge['jurisdiction'] for charge in charges})

    def test_only_the_home_state_is_billed(self):
        licenses = _pair(jurisdiction='oh', issued=date(2020, 1, 1)) + _pair(jurisdiction='ne', issued=date(2024, 1, 1))
        self.assertEqual(['ne'], [charge['jurisdiction'] for charge in self._charges(licenses)])

    def test_unqualified_home_pair_does_not_fall_back_to_an_older_state(self):
        licenses = _pair(jurisdiction='oh') + _pair(
            jurisdiction='ne', issued=date(2024, 1, 1), jurisdictionUploadedCompactEligibility='ineligible'
        )
        self.assertEqual([], self._charges(licenses))

    def test_home_move_bills_the_new_state_and_not_the_old_one(self):
        licenses = _pair(jurisdiction='oh') + _pair(jurisdiction='ne', issued=date(2024, 1, 1))
        charges = self._charges(licenses, [_paid(jurisdiction='oh')])
        self.assertEqual([('ne', 'new')], [(c['jurisdiction'], c['category']) for c in charges])

    def test_return_within_the_paid_term_is_free(self):
        self.assertEqual([], self._charges(_pair(), [_paid()]))

    def test_later_expiration_is_a_renewal(self):
        renewed = date(2029, 6, 30)
        charges = self._charges(_pair(expires=renewed), [_paid()])
        self.assertEqual([('renewal', renewed)], [(c['category'], c['paidThrough']) for c in charges])

    def test_single_state_renewal_alone_is_free(self):
        licenses = [_license('single-state', expires=date(2029, 6, 30)), _license('multi-state')]
        self.assertEqual([], self._charges(licenses, [_paid()]))

    def test_second_type_is_billed_after_the_paid_term_ends(self):
        charges = self._charges(
            _pair(license_type=LMSW, expires=date(2030, 1, 1)),
            [_paid(paid_through=date(2026, 1, 1))],
        )
        self.assertEqual([(LMSW, 'renewal')], [(c['licenseType'], c['category']) for c in charges])

    def test_nothing_new_in_the_upload_is_not_billed_after_the_paid_term_ends(self):
        licenses = _pair(license_type=LMSW, expires=date(2030, 1, 1))
        expired_term = [_paid(paid_through=date(2026, 1, 1))]
        self.assertEqual([], self._charges(licenses, expired_term, previous=licenses))

    def test_second_type_is_billed_on_its_own_renewal_after_the_paid_term(self):
        charges = self._charges(
            _pair(license_type=LMSW, expires=date(2030, 1, 1)),
            [_paid(paid_through=date(2026, 1, 1))],
            previous=_pair(license_type=LMSW, expires=date(2028, 1, 1)),
        )
        self.assertEqual([(LMSW, 'renewal')], [(c['licenseType'], c['category']) for c in charges])
