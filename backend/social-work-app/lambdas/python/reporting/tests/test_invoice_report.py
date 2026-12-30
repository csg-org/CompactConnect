"""CSV and zip content of the socw monthly invoice."""

import csv
import io
import sys
import unittest
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

HEADERS = [
    'Jurisdiction',
    'First Name',
    'Last Name',
    'Home State',
    'License Type',
    'License Number',
    'Category',
    'Privilege Date',
    'Trigger',
    'Multi-State Date Issued',
    'Multi-State Date Uploaded',
    'Single-State Date Issued',
    'Single-State Date Uploaded',
    'Fee',
]

CHARGE = {
    'jurisdiction': 'oh',
    'givenName': '=Ada',
    'familyName': 'Lovelace',
    'licenseType': 'licensed clinical social worker',
    'licenseNumber': 'A1',
    'category': 'new',
    'privilegeDate': '2026-09-10',
    'trigger': 'multiStateUpload',
    'multiStateDateOfIssuance': '2022-04-05',
    'multiStateDateUploaded': '2026-09-10',
    'singleStateDateOfIssuance': '2021-02-03',
}


class TestInvoiceCsv(unittest.TestCase):
    def test_rows_and_totals(self):
        from invoice_report import state_invoice_csv

        rows = list(csv.reader(io.StringIO(state_invoice_csv('Ohio', [CHARGE], 20))))

        self.assertEqual(HEADERS, rows[0])
        self.assertEqual(
            [
                'Ohio',
                "'=Ada",
                'Lovelace',
                'OH',
                'licensed clinical social worker',
                'A1',
                'New',
                '2026-09-10',
                'multiStateUpload',
                '2022-04-05',
                '2026-09-10',
                '2021-02-03',
                '',
                '$20.00',
            ],
            rows[1],
        )
        self.assertEqual([['Total Billable', '1'], ['Total Owed', '$20.00']], rows[-2:])

    def test_one_object_key_per_month_and_run(self):
        from invoice_report import invoice_object_key, run_stamp

        stamp = run_stamp(datetime(2026, 10, 2, 6, 0, tzinfo=UTC))

        self.assertEqual(
            'compact/socw/reports/invoices/2026/09/invoice-2026-09-run-2026-10-02T060000Z.zip',
            invoice_object_key('socw', '2026-09', stamp),
        )
