"""Build the socw invoice: one CSV per state, zipped."""

from __future__ import annotations

import io
import re
from datetime import UTC, datetime
from zipfile import ZIP_DEFLATED, ZipFile

CSV_HEADERS = [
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
SPREADSHEET_FORMULA_START = re.compile(r'^[-+=@\t\r\n\uFF1D\uFF0B\uFF0D\uFF20]')
BILLING_MONTH = re.compile(r'^\d{4}-(0[1-9]|1[0-2])$')


def previous_billing_month(now: datetime) -> str:
    """The calendar month before now, in UTC."""
    now = now.astimezone(UTC)
    year, month = (now.year - 1, 12) if now.month == 1 else (now.year, now.month - 1)
    return f'{year:04d}-{month:02d}'


def run_stamp(now: datetime) -> str:
    """UTC date and time this report was generated, safe to put in a file name."""
    return now.astimezone(UTC).strftime('%Y-%m-%dT%H%M%SZ')


def invoice_object_key(compact: str, billing_month: str, generated_at: str) -> str:
    """A later run of the same month writes a new key, so the zip that was emailed is left in place."""
    year, month = billing_month.split('-')
    filename = f'invoice-{billing_month}-run-{generated_at}.zip'
    return f'compact/{compact}/reports/invoices/{year}/{month}/{filename}'


def invoice_filename(billing_month: str, jurisdiction_name: str, generated_at: str) -> str:
    slug = re.sub(r'[^a-z0-9]+', '-', jurisdiction_name.lower()).strip('-')
    return f'{slug}-invoice-{billing_month}-run-{generated_at}.csv'


def format_currency(amount: int) -> str:
    return f'${amount:.2f}'


def _csv_cell(value: str) -> str:
    text = f"'{value}" if SPREADSHEET_FORMULA_START.match(value) else value
    if re.search(r'[",\r\n]', text):
        return f'"{text.replace(chr(34), chr(34) * 2)}"'
    return text


def state_invoice_csv(jurisdiction_name: str, charges: list[dict], fee: int) -> str:
    rows: list[list[str]] = [CSV_HEADERS]
    for charge in charges:
        rows.append(
            [
                jurisdiction_name,
                charge.get('givenName', ''),
                charge.get('familyName', ''),
                charge['jurisdiction'].upper(),
                charge['licenseType'],
                charge['licenseNumber'],
                charge['category'].capitalize(),
                charge['privilegeDate'],
                charge['trigger'],
                charge.get('multiStateDateOfIssuance', ''),
                charge.get('multiStateDateUploaded', ''),
                charge.get('singleStateDateOfIssuance', ''),
                charge.get('singleStateDateUploaded', ''),
                format_currency(fee),
            ]
        )
    rows.append([])
    rows.append(['Total Billable', str(len(charges))])
    rows.append(['Total Owed', format_currency(fee * len(charges))])
    return ''.join(f'{",".join(_csv_cell(cell) for cell in row)}\n' for row in rows)


def invoice_zip(entries: list[tuple[str, str]]) -> bytes:
    """entries are (filename, csv text)."""
    buffer = io.BytesIO()
    with ZipFile(buffer, 'w', compression=ZIP_DEFLATED) as archive:
        for filename, content in entries:
            archive.writestr(filename, content.encode('utf-8'))
    return buffer.getvalue()
