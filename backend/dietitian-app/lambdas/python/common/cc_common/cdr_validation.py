"""
Validation of license records against the external CDR credential service.

The CDR service is given a list of credential ids (rdCredId) and returns the practitioner it has on file for each. We
compare that practitioner's name and birthday with the license we hold to confirm the credential belongs to them.

Nothing in here logs names or birthdays: they are PII and the only thing we need to report is which field differed.
"""

import json
import time
import unicodedata
from collections.abc import Collection, Iterable
from dataclasses import dataclass, field
from datetime import date
from enum import StrEnum

import requests

from cc_common.config import config, logger
from cc_common.exceptions import CCInternalException

# The CDR service reports a credential as active with this value in CredStatus
CDR_ACTIVE_STATUS = 'Y'

# (our license field, the CDR response field) for every field that has to match
COMPARED_FIELDS = (
    ('givenName', 'FirstName'),
    ('familyName', 'LastName'),
    ('dateOfBirth', 'Birthday'),
)

REQUEST_TIMEOUT_SECONDS = (5, 30)  # (connect, read)
MAX_ATTEMPTS = 3
RETRYABLE_STATUS_CODES = frozenset({429, 500, 502, 503, 504})
MAX_RETRY_AFTER_SECONDS = 30


class CdrValidationStatus(StrEnum):
    VALID = 'VALID'
    INVALID = 'INVALID'


class CdrValidationReason(StrEnum):
    """Why a license failed validation. Each value corresponds to one of the state notification emails."""

    # No rdCredId was uploaded, so there was nothing to look up
    ID_NOT_UPLOADED = 'ID_NOT_UPLOADED'
    # CDR has no practitioner for the id (the response is blank, or the id is missing from it)
    ID_NOT_FOUND = 'ID_NOT_FOUND'
    # CDR found the practitioner but the credential is not active, and their details match
    ID_INVALID = 'ID_INVALID'
    # The credential is active, but the practitioner's details do not match the license
    DETAILS_MISMATCH = 'DETAILS_MISMATCH'
    # The credential is not active, and the practitioner's details do not match the license
    ID_INVALID_AND_DETAILS_MISMATCH = 'ID_INVALID_AND_DETAILS_MISMATCH'


@dataclass(frozen=True)
class CdrValidationOutcome:
    status: CdrValidationStatus
    reason: CdrValidationReason | None = None
    # License field names, in COMPARED_FIELDS order
    mismatched_fields: tuple[str, ...] = field(default_factory=tuple)


VALID_OUTCOME = CdrValidationOutcome(status=CdrValidationStatus.VALID)
ID_NOT_UPLOADED_OUTCOME = CdrValidationOutcome(
    status=CdrValidationStatus.INVALID, reason=CdrValidationReason.ID_NOT_UPLOADED
)
ID_NOT_FOUND_OUTCOME = CdrValidationOutcome(status=CdrValidationStatus.INVALID, reason=CdrValidationReason.ID_NOT_FOUND)


# Letters that Unicode does not decompose into a base letter plus an accent, so stripping accents leaves them alone.
# Mapped to the plain letters they are commonly written as.
_UNDECOMPOSABLE_LETTERS = str.maketrans(
    {'ð': 'd', 'đ': 'd', 'þ': 'th', 'ø': 'o', 'ł': 'l', 'æ': 'ae', 'œ': 'oe', 'ı': 'i'}
)
# Characters Unicode counts as letters that are used as apostrophes
_APOSTROPHE_LETTERS = frozenset('\u02b9\u02bb\u02bc\u02bd')


def normalize_name(value: str | None) -> str:
    """
    Reduce a name to a form that is safe to compare: accents removed, case folded, and everything that is not a
    letter or digit dropped. "O'Brien" and 'OBrien', or 'Mary-Jane', 'Mary Jane' and 'MaryJane', are the same name.
    """
    if not value:
        return ''
    decomposed = unicodedata.normalize('NFKD', str(value))
    without_accents = ''.join(char for char in decomposed if not unicodedata.combining(char))
    folded = without_accents.casefold().translate(_UNDECOMPOSABLE_LETTERS)
    # Spaces, hyphens, apostrophes and periods are written differently from one system to the next, so none of them
    # count. The letters some systems use as apostrophes (such as the Hawaiian okina) do not count either.
    return ''.join(char for char in folded if char.isalnum() and char not in _APOSTROPHE_LETTERS)


def _parse_date(value: str | date | None) -> date | None:
    if isinstance(value, date):
        return value
    if not value:
        return None
    try:
        # CDR may include a time component; only the date matters
        return date.fromisoformat(str(value).strip()[:10])
    except ValueError:
        return None


def _is_blank_practitioner(practitioner: dict) -> bool:
    """CDR answers for an unknown id with an entry whose details are all empty"""
    return not any(str(practitioner.get(cdr_field) or '').strip() for _, cdr_field in COMPARED_FIELDS)


def find_mismatched_fields(*, given_name: str, family_name: str, date_of_birth: date, practitioner: dict) -> tuple:
    """Return the license fields that differ from the CDR practitioner, in a stable order."""
    license_values = {'givenName': given_name, 'familyName': family_name, 'dateOfBirth': date_of_birth}
    mismatched = []
    for license_field, cdr_field in COMPARED_FIELDS:
        cdr_value = practitioner.get(cdr_field)
        if license_field == 'dateOfBirth':
            expected = _parse_date(license_values[license_field])
            matches = expected is not None and expected == _parse_date(cdr_value)
        else:
            expected = normalize_name(license_values[license_field])
            matches = bool(expected) and expected == normalize_name(cdr_value)
        if not matches:
            mismatched.append(license_field)
    return tuple(mismatched)


def evaluate_license(
    *,
    rd_cred_id: str | None,
    alternate_validation_path: bool | None,
    given_name: str,
    family_name: str,
    date_of_birth: date,
    practitioners: dict[str, dict],
) -> CdrValidationOutcome:
    """
    Decide the validation outcome of one license.

    :param practitioners: The CDR practitioners returned for this batch of lookups, keyed by credential id. Callers
        only need to look an id up if :func:`requires_cdr_lookup` is true for the license.
    """
    if alternate_validation_path:
        # The state validates this credential through another path, so CDR is not consulted
        return VALID_OUTCOME
    if not rd_cred_id:
        return ID_NOT_UPLOADED_OUTCOME

    practitioner = practitioners.get(rd_cred_id)
    if practitioner is None or _is_blank_practitioner(practitioner):
        return ID_NOT_FOUND_OUTCOME

    credential_active = str(practitioner.get('CredStatus') or '').strip().upper() == CDR_ACTIVE_STATUS
    mismatched_fields = find_mismatched_fields(
        given_name=given_name, family_name=family_name, date_of_birth=date_of_birth, practitioner=practitioner
    )

    if credential_active and not mismatched_fields:
        return VALID_OUTCOME
    if credential_active:
        reason = CdrValidationReason.DETAILS_MISMATCH
    elif mismatched_fields:
        reason = CdrValidationReason.ID_INVALID_AND_DETAILS_MISMATCH
    else:
        reason = CdrValidationReason.ID_INVALID
    return CdrValidationOutcome(status=CdrValidationStatus.INVALID, reason=reason, mismatched_fields=mismatched_fields)


def requires_cdr_lookup(*, rd_cred_id: str | None, alternate_validation_path: bool | None) -> bool:
    """Only licenses that have an id and are not validated by another path need a call to the CDR service"""
    return bool(rd_cred_id) and not alternate_validation_path


@dataclass
class CdrLookupResult:
    # CDR practitioner entries by credential id. Ids the service did not answer for are simply absent.
    practitioners: dict[str, dict] = field(default_factory=dict)
    # Ids whose request could not be completed (so we do not know whether CDR has them), to be retried later
    failed_ids: set[str] = field(default_factory=set)


# Cached for the life of the Lambda container, like the other secrets we read
_CDR_TOKEN: str | None = None


def _get_cdr_token() -> str:
    global _CDR_TOKEN  # noqa: PLW0603 global-statement
    if _CDR_TOKEN is None:
        logger.info('Loading CDR validation token')
        try:
            _CDR_TOKEN = json.loads(
                config.secrets_manager_client.get_secret_value(
                    SecretId=f'compact-connect/env/{config.environment_name}/cdr/token'
                )['SecretString']
            )['token']
        except Exception as e:
            logger.error('Failed to load CDR validation token', error=str(e))
            raise CCInternalException('Failed to load CDR validation token') from e
    return _CDR_TOKEN


class CdrValidationClient:
    """
    Looks credential ids up in the CDR service, many ids to a request.

    A failure to reach the service for one request never discards what other requests returned: the ids in the
    failed request are reported back so that only they are retried.
    """

    def __init__(self, *, batch_size: int | None = None, sleep=None):
        self._batch_size = batch_size or config.cdr_validation_batch_size
        # looked up when used rather than bound at import, so that time.sleep can be patched in tests
        self._sleep = sleep or (lambda seconds: time.sleep(seconds))

    def lookup(self, ids: Collection[str]) -> CdrLookupResult:
        result = CdrLookupResult()
        unique_ids = sorted(set(ids))
        if not unique_ids:
            return result

        # Resolved before the first request so a missing token fails the whole lookup loudly rather than per-batch
        token = _get_cdr_token()
        for chunk in self._chunks(unique_ids, self._batch_size):
            try:
                result.practitioners.update(self._request_chunk(chunk, token))
            except Exception as e:  # noqa: BLE001 broad-exception-caught
                logger.error('CDR validation request failed', id_count=len(chunk), error=str(e))
                result.failed_ids.update(chunk)
        logger.info(
            'CDR lookup complete',
            requested=len(unique_ids),
            found=len(result.practitioners),
            failed=len(result.failed_ids),
        )
        return result

    @staticmethod
    def _chunks(items: list[str], size: int) -> Iterable[list[str]]:
        for start in range(0, len(items), size):
            yield items[start : start + size]

    def _request_chunk(self, ids: list[str], token: str) -> dict[str, dict]:
        response = self._post_with_retry(ids, token)
        try:
            practitioners = response.json()['Practitioners']
        except (ValueError, KeyError, TypeError) as e:
            raise CCInternalException('CDR response was not in the expected format') from e
        if not isinstance(practitioners, list):
            raise CCInternalException('CDR response was not in the expected format')

        requested = set(ids)
        # Index by id so that matching licenses to practitioners afterwards is a dict lookup, not a scan
        return {
            str(practitioner['ID']).strip(): practitioner
            for practitioner in practitioners
            if isinstance(practitioner, dict) and str(practitioner.get('ID', '')).strip() in requested
        }

    def _post_with_retry(self, ids: list[str], token: str) -> requests.Response:
        last_error: Exception | None = None
        for attempt in range(1, MAX_ATTEMPTS + 1):
            delay = 2 ** (attempt - 1)
            try:
                response = requests.post(
                    config.cdr_validation_endpoint,
                    headers={'Authorization': f'Bearer {token}', 'Content-Type': 'application/json'},
                    data=json.dumps({'ids': ','.join(ids)}),
                    timeout=REQUEST_TIMEOUT_SECONDS,
                )
            except (requests.ConnectionError, requests.Timeout) as e:
                last_error = e
            else:
                if response.ok:
                    return response
                if response.status_code not in RETRYABLE_STATUS_CODES:
                    # e.g. a rejected token: retrying will not help
                    raise CCInternalException(f'CDR service rejected the request with status {response.status_code}')
                last_error = CCInternalException(f'CDR service responded with status {response.status_code}')
                retry_after = response.headers.get('Retry-After', '')
                if retry_after.isdigit():
                    delay = min(int(retry_after), MAX_RETRY_AFTER_SECONDS)
            if attempt < MAX_ATTEMPTS:
                logger.warning('CDR validation request failed, retrying', attempt=attempt, delay_seconds=delay)
                self._sleep(delay)
        raise CCInternalException('CDR service did not respond successfully') from last_error
