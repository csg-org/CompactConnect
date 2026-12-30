"""The socw invoice billing rule, shared by license ingest and the monthly reporter.

A state is charged once per person per license term, when the uploaded licenses would confer privileges:
a single-state and multi-state license of one type in the home state, both uploaded as eligible and active,
and unexpired. Encumbrances and whether any state is live are deliberately ignored.

A charge needs an upload behind it: a home pair that newly qualifies, or whose multi-state expiration moves
later. Time passing, such as another license type's paid term ending, never creates a charge by itself.

Functions accept license and charge dicts either as loaded by our schemas or as read from DynamoDB.
"""

from datetime import UTC, date, datetime

from cc_common.config import config
from cc_common.data_model.provider_record_util import ProviderRecordUtility
from cc_common.data_model.schema.common import LicenseScopeEnum

INVOICE_CHARGE_TYPE = 'invoiceCharge'
NEW = 'new'
RENEWAL = 'renewal'

_SINGLE = LicenseScopeEnum.SINGLE_STATE.value
_MULTI = LicenseScopeEnum.MULTI_STATE.value


def _as_date(value) -> date | None:
    if value is None or value == '':
        return None
    if isinstance(value, str):
        value = date.fromisoformat(value) if len(value) == 10 else datetime.fromisoformat(value)
    if isinstance(value, datetime):
        return value.astimezone(UTC).date()
    return value


def is_qualified(license_record: dict, as_of: date) -> bool:
    """Whether the license, as the state uploaded it, counts toward conferring privileges."""
    return (
        license_record['jurisdictionUploadedCompactEligibility'] == 'eligible'
        and license_record['jurisdictionUploadedLicenseStatus'] == 'active'
        and _as_date(license_record['dateOfExpiration']) >= as_of
    )


def _pair(license_records: list[dict], jurisdiction: str, license_type: str) -> dict[str, dict]:
    return {
        record['licenseScope']: record
        for record in license_records
        if record['jurisdiction'] == jurisdiction and record['licenseType'] == license_type
    }


def _qualified_home_pairs(license_records: list[dict], as_of: date) -> list[dict]:
    """For each license type, the home pair if both of its licenses qualify.

    The home pair is chosen the way privileges are generated: the most recently issued or renewed
    multi-state license that has a paired single-state license. An unqualified home pair does not
    fall back to another state.
    """
    pairs = []
    for license_type in sorted({record['licenseType'] for record in license_records}):
        paired_multi = [
            {
                **record,
                'dateOfIssuance': _as_date(record['dateOfIssuance']),
                'dateOfRenewal': _as_date(record.get('dateOfRenewal')),
            }
            for record in license_records
            if record['licenseType'] == license_type
            and record['licenseScope'] == _MULTI
            and _SINGLE in _pair(license_records, record['jurisdiction'], license_type)
        ]
        home = ProviderRecordUtility.find_most_recently_issued_or_renewed_license(
            paired_multi, LicenseScopeEnum.MULTI_STATE
        )
        if home is None:
            continue
        pair = _pair(license_records, home['jurisdiction'], license_type)
        if all(is_qualified(record, as_of) for record in pair.values()):
            pairs.append(
                {
                    'jurisdiction': home['jurisdiction'],
                    'licenseType': license_type,
                    'paidThrough': _as_date(pair[_MULTI]['dateOfExpiration']),
                }
            )
    return pairs


def billable_charges(
    license_records: list[dict],
    billing_records: list[dict],
    as_of: date,
    previous_license_records: list[dict] = (),
) -> list[dict]:
    """The charges an upload makes owed for one person, at most one per state.

    :param license_records: all of the person's license records
    :param billing_records: the person's existing invoice charge records
    :param as_of: the date licenses must be unexpired on, and paid terms are measured against
    :param previous_license_records: the license records as they were before the upload
    :return: dicts of jurisdiction, licenseType, category and paidThrough
    """
    before = {
        (pair['jurisdiction'], pair['licenseType']): pair['paidThrough']
        for pair in _qualified_home_pairs(list(previous_license_records), as_of)
    }
    pairs = [
        pair
        for pair in _qualified_home_pairs(license_records, as_of)
        if pair['paidThrough'] > before.get((pair['jurisdiction'], pair['licenseType']), date.min)
    ]
    charges = []
    for jurisdiction in sorted({pair['jurisdiction'] for pair in pairs}):
        billed = [record for record in billing_records if record['jurisdiction'] == jurisdiction]
        term_is_paid = any(_as_date(record['paidThrough']) >= as_of for record in billed)
        due = []
        for pair in pairs:
            if pair['jurisdiction'] != jurisdiction:
                continue
            paid_for_type = [
                _as_date(record['paidThrough']) for record in billed if record['licenseType'] == pair['licenseType']
            ]
            # A billed license type is charged again when its expiration moves past what was paid for.
            # A license type not yet billed here is free while another type's term is still paid.
            if paid_for_type:
                if pair['paidThrough'] > max(paid_for_type):
                    due.append(pair)
            elif not term_is_paid:
                due.append(pair)
        if due:
            pair = max(due, key=lambda candidate: candidate['paidThrough'])
            charges.append({**pair, 'category': RENEWAL if billed else NEW})
    return charges


def build_charge_record(
    *,
    compact: str,
    provider_id,
    charge: dict,
    license_records: list[dict],
    trigger: str,
    privilege_date: date,
    billing_month: str,
    upload_jurisdiction: str,
) -> dict:
    """The DynamoDB item recording a charge. It carries everything the invoice line shows."""
    jurisdiction = charge['jurisdiction']
    pair = _pair(license_records, jurisdiction, charge['licenseType'])
    multi = pair[_MULTI]
    abbreviation = config.license_type_abbreviations[compact][charge['licenseType']]
    paid_through = charge['paidThrough'].isoformat()
    record = {
        'pk': f'{compact}#PROVIDER#{provider_id}',
        'sk': f'{compact}#PROVIDER#invoice/{jurisdiction}/{privilege_date}/{abbreviation}/{paid_through}#',
        'type': INVOICE_CHARGE_TYPE,
        'compact': compact,
        'providerId': str(provider_id),
        'jurisdiction': jurisdiction,
        'givenName': multi['givenName'],
        'familyName': multi['familyName'],
        'licenseType': charge['licenseType'],
        'licenseNumber': multi['licenseNumber'],
        'category': charge['category'],
        'trigger': trigger,
        # The state whose upload made this due, so a rollback of its uploads can remove it
        'uploadJurisdiction': upload_jurisdiction,
        'privilegeDate': privilege_date.isoformat(),
        'paidThrough': paid_through,
        'createDate': config.current_standard_datetime.isoformat(),
        'dateOfUpdate': config.current_standard_datetime.isoformat(),
        'invoiceMonthGSIPK': f'C#{compact}#INVOICE#{billing_month}',
        'invoiceMonthGSISK': f'J#{jurisdiction}#PID#{provider_id}#LT#{abbreviation}#{paid_through}',
    }
    for prefix, scope in (('singleState', _SINGLE), ('multiState', _MULTI)):
        for field, source in (('DateOfIssuance', 'dateOfIssuance'), ('DateUploaded', 'firstUploadDate')):
            value = _as_date(pair[scope].get(source))
            if value:
                record[f'{prefix}{field}'] = value.isoformat()
    return record
