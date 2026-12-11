import json
from copy import deepcopy
from datetime import datetime
from unittest.mock import patch

from tests import TstLambdas

# Fixture licenses expire 2025-04-04. The license response mixin marks a license
# inactive once that date has passed, so these tests freeze the clock the mixin reads.
_BEFORE_LICENSE_EXPIRATION = datetime.fromisoformat('2025-04-01T12:00:00+00:00')


class TestSanitizeProviderData(TstLambdas):
    def setUp(self):
        super().setUp()
        from cc_common.data_model.schema.license.api import config as license_config

        expiration = patch.object(
            type(license_config),
            'current_standard_datetime',
            _BEFORE_LICENSE_EXPIRATION,
        )
        expiration.start()
        self.addCleanup(expiration.stop)

    def _fixture(self) -> dict:
        with open('tests/resources/api/provider-detail-response.json') as f:
            return json.load(f)

    def _detail_schema(self, *, read_private: bool):
        from cc_common.data_model.psypact_privilege_schema import (
            PsypactProviderDetailGeneralResponseSchema,
            PsypactProviderDetailReadPrivateResponseSchema,
        )

        if read_private:
            return PsypactProviderDetailReadPrivateResponseSchema()
        return PsypactProviderDetailGeneralResponseSchema()

    def _assert_generated_privilege(self, provider: dict):
        self.assertTrue(provider['privileges'])
        # Privileges are generated at read time, so the stored purchase id is not returned.
        self.assertNotIn('privilegeId', provider['privileges'][0])

    def when_expecting_full_provider_record_returned(self, scopes: set[str]):
        from cc_common.utils import sanitize_provider_data_based_on_caller_scopes

        fixture = self._fixture()
        resp = sanitize_provider_data_based_on_caller_scopes(
            compact='aslp',
            provider=deepcopy(fixture),
            scopes=scopes,
        )
        expected = self._detail_schema(read_private=True).load(deepcopy(fixture))

        self.assertEqual(resp, expected)
        self._assert_generated_privilege(resp)
        self.assertIn('ssnLastFour', resp)
        self.assertIn('dateOfBirth', resp)
        self.assertIn('documentKeys', resp['militaryAffiliations'][0])

    def test_full_provider_record_returned_if_caller_has_compact_read_private_permissions(self):
        self.when_expecting_full_provider_record_returned(
            scopes={'openid', 'email', 'aslp/readGeneral', 'aslp/readPrivate'}
        )

    def test_full_provider_record_returned_if_caller_has_read_private_permissions_for_license_jurisdiction(self):
        self.when_expecting_full_provider_record_returned(
            scopes={'openid', 'email', 'aslp/readGeneral', 'oh/aslp.readPrivate'}
        )

    def test_full_provider_record_returned_if_caller_has_read_private_permissions_for_privileges_jurisdiction(self):
        self.when_expecting_full_provider_record_returned(
            scopes={'openid', 'email', 'aslp/readGeneral', 'ne/aslp.readPrivate'}
        )

    def when_testing_general_provider_info_returned(self, scopes: set[str]):
        from cc_common.utils import sanitize_provider_data_based_on_caller_scopes

        fixture = self._fixture()
        resp = sanitize_provider_data_based_on_caller_scopes(
            compact='aslp',
            provider=deepcopy(fixture),
            scopes=scopes,
        )
        expected = self._detail_schema(read_private=False).load(deepcopy(fixture))

        self.assertEqual(resp, expected)
        self._assert_generated_privilege(resp)
        self.assertNotIn('ssnLastFour', resp)
        self.assertNotIn('dateOfBirth', resp)
        self.assertNotIn('militaryStatusNote', resp)
        self.assertNotIn('documentKeys', resp['militaryAffiliations'][0])

    def test_sanitized_provider_record_returned_if_caller_does_not_have_read_private_permissions_for_jurisdiction(
        self,
    ):
        # test provider has a license in oh and privilege in ne
        self.when_testing_general_provider_info_returned(
            scopes={'openid', 'email', 'aslp/readGeneral', 'az/aslp.readPrivate'}
        )

    def test_sanitized_provider_record_returned_if_caller_does_not_have_any_read_private_permissions(self):
        self.when_testing_general_provider_info_returned(scopes={'openid', 'email', 'aslp/readGeneral'})
