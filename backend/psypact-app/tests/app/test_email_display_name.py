from unittest import TestCase

from stacks.email_display_name import psypact_email_display_name


class TestPsypactEmailDisplayName(TestCase):
    def test_prod_is_psypact(self):
        self.assertEqual('Psypact', psypact_email_display_name('prod'))

    def test_test_appends_environment(self):
        self.assertEqual('Psypact Test', psypact_email_display_name('test'))

    def test_beta_appends_environment(self):
        self.assertEqual('Psypact Beta', psypact_email_display_name('beta'))

    def test_hyphenated_sandbox_is_title_cased(self):
        self.assertEqual('Psypact My Sandbox', psypact_email_display_name('my-sandbox'))
