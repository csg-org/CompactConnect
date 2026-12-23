from dataclasses import dataclass
from enum import Enum

from boto3.dynamodb.types import TypeDeserializer, TypeSerializer
from botocore.exceptions import ClientError
from cc_common.cdr_validation import (
    CdrValidationClient,
    CdrValidationOutcome,
    CdrValidationStatus,
    evaluate_license,
    requires_cdr_lookup,
)
from cc_common.config import config, logger
from cc_common.data_model.schema.data_event.api import CdrValidationRequestedEventDetailSchema
from cc_common.data_model.schema.license import LicenseData
from cc_common.email_service_client import CdrValidationFailedLicense
from cc_common.utils import sqs_batch_handler

# DynamoDB allows at most 100 keys in one BatchGetItem
BATCH_GET_MAX_KEYS = 100

_deserializer = TypeDeserializer()
_serializer = TypeSerializer()

# One license: (compact, provider id, jurisdiction, license type abbreviation)
LicenseKey = tuple[str, str, str, str]


@dataclass(frozen=True)
class CdrValidationResult:
    """The outcome of validating one license, with what it replaced so callers can tell whether it changed."""

    license: LicenseData
    outcome: CdrValidationOutcome
    previous_status: str | None
    previous_reason: str | None
    previous_mismatched_fields: tuple[str, ...]
    # The license's dateOfUpdate as it was read: the outcome is only stored if the license is still at this version
    read_version: str | None = None

    @property
    def should_notify_state(self) -> bool:
        """Whether the state needs to be told about this result"""
        return (
            self.outcome.status == CdrValidationStatus.INVALID
            # a state that validates this license some other way has nothing to be told
            and not self.license.alternateValidationPath
        )

    @property
    def changed(self) -> bool:
        return (
            self.outcome.status != self.previous_status
            or self.outcome.reason != self.previous_reason
            or self.outcome.mismatched_fields != self.previous_mismatched_fields
        )


@sqs_batch_handler
def cdr_validation_listener(records: list[dict]):
    """
    Validate licenses against the external CDR service.

    Each message names a license that was just uploaded or whose standing changed. A batch is processed together
    so that a license named by several messages is validated once, and so that the credential ids of every license in
    the batch go to the CDR service in as few requests as possible.

    Only the messages whose license could not be validated (for example because the CDR service was unavailable)
    are reported as failures, so only they are retried.
    """
    message_ids_by_license, triggers_by_license, failed_message_ids = _parse_requests(records)
    if message_ids_by_license:
        _results, failed_keys = validate_licenses(list(message_ids_by_license), triggers_by_license)
        for key in failed_keys:
            failed_message_ids.update(message_ids_by_license[key])

    return {'batchItemFailures': [{'itemIdentifier': message_id} for message_id in sorted(failed_message_ids)]}


def _parse_requests(
    records: list[dict],
) -> tuple[dict[LicenseKey, list[str]], dict[LicenseKey, set[str]], set[str]]:
    """Group the messages by the license they name, so each license is handled once however many ask for it."""
    schema = CdrValidationRequestedEventDetailSchema()
    message_ids_by_license: dict[LicenseKey, list[str]] = {}
    triggers_by_license: dict[LicenseKey, set[str]] = {}
    failed_message_ids: set[str] = set()
    for record in records:
        try:
            detail = schema.load(record['body']['detail'])
            key = (
                detail['compact'],
                str(detail['providerId']),
                detail['jurisdiction'],
                detail['licenseTypeAbbreviation'],
            )
        except Exception as e:  # noqa: BLE001 broad-exception-caught
            logger.error('Invalid CDR validation request', message_id=record['messageId'], exc_info=e)
            failed_message_ids.add(record['messageId'])
            continue
        message_ids_by_license.setdefault(key, []).append(record['messageId'])
        triggers_by_license.setdefault(key, set()).add(detail['trigger'])
    return message_ids_by_license, triggers_by_license, failed_message_ids


def validate_licenses(
    keys: list[LicenseKey], triggers_by_license: dict[LicenseKey, set[str]] | None = None
) -> tuple[list[CdrValidationResult], set[LicenseKey]]:
    """
    Validate each license, tell the state about the failures it needs to hear about, and store the results on the
    licenses.

    The result is stored before the state is told, and only if the license has not changed, and no other validation
    has stored a result, since it was read. A state is therefore never told about a result that was thrown away as
    stale. If telling the state fails, the message is retried and the license validated and reported again, so a
    report is never lost (it can be sent twice).

    :param triggers_by_license: Why each license is being validated (CdrValidationTrigger values)
    :return: The results, and the keys of the licenses that could not be validated and should be retried.
    """
    triggers_by_license = triggers_by_license or {}
    # Taken before the licenses are read, so a result stored by anyone else after this is a result we have not seen
    read_time = config.current_standard_datetime.isoformat()
    licenses, versions = _get_licenses(keys)
    failed_keys: set[LicenseKey] = set()

    # Licenses that need CDR, by credential id, so each id is requested once even if several licenses share it
    ids_to_look_up: set[str] = set()
    for license_data in licenses.values():
        if requires_cdr_lookup(
            rd_cred_id=license_data.rdCredId, alternate_validation_path=license_data.alternateValidationPath
        ):
            if ',' in license_data.rdCredId:
                # The request format separates ids with commas, so this id could never be looked up. It cannot
                # match a practitioner, which evaluate_license reports as not found.
                logger.warning('Credential id contains a comma, it will not be sent to CDR')
                continue
            ids_to_look_up.add(license_data.rdCredId)

    lookup = CdrValidationClient().lookup(ids_to_look_up)

    results: dict[LicenseKey, CdrValidationResult] = {}
    for key, license_data in licenses.items():
        if license_data.rdCredId in lookup.failed_ids and not license_data.alternateValidationPath:
            # We do not know what CDR would have said, so record nothing and let the message be retried
            failed_keys.add(key)
            continue
        results[key] = CdrValidationResult(
            license=license_data,
            outcome=evaluate_license(
                rd_cred_id=license_data.rdCredId,
                alternate_validation_path=license_data.alternateValidationPath,
                given_name=license_data.givenName,
                family_name=license_data.familyName,
                date_of_birth=license_data.dateOfBirth,
                practitioners=lookup.practitioners,
            ),
            previous_status=license_data.cdrValidationStatus,
            previous_reason=license_data.cdrValidationReason,
            previous_mismatched_fields=tuple(license_data.cdrValidationMismatchedFields),
            read_version=versions.get(key),
        )

    # Store first, then tell the states about what was stored. A result that is thrown away because the license
    # changed while it was being validated is never emailed, so a state is not told about a problem in data that has
    # already been replaced. If an email then fails, the message is retried: the license is validated again and the
    # state told again, so the report is not lost (it may be repeated).
    stored_results = {}
    for key, result in results.items():
        if key in failed_keys:
            continue
        try:
            stored = _store_outcome(key, result.outcome, read_version=result.read_version, read_time=read_time)
            if stored is StoreResult.CHANGED:
                # The license changed while it was being validated, so this result may describe data that is no
                # longer there. Validate it again from what is there now.
                failed_keys.add(key)
                continue
            if stored is StoreResult.GONE:
                # The license was removed while it was being validated. Nothing was written, there is nothing left to
                # validate, and the state must not be told about data that no longer exists.
                continue
        except Exception as e:  # noqa: BLE001 broad-exception-caught
            logger.error('Failed to store CDR validation result', exc_info=e)
            failed_keys.add(key)
            continue
        stored_results[key] = result

    failed_keys |= _notify_states(stored_results)

    # Licenses that no longer exist cannot be validated and never will be, so they are not retried
    logger.info(
        'Validated licenses',
        requested=len(keys),
        found=len(licenses),
        validated=len(stored_results),
        failed=len(failed_keys),
        changed=sum(1 for result in stored_results.values() if result.changed),
    )
    return list(stored_results.values()), failed_keys


def _notify_states(results: dict[LicenseKey, CdrValidationResult]) -> set[LicenseKey]:
    """
    Tell each state about the licenses it uploaded that failed validation. A state gets one email for each way its
    licenses failed, listing all of them, however many licenses were validated together.

    :return: The keys of the licenses whose state could not be told, which must be retried.
    """
    to_notify: dict[tuple[str, str, str], dict[LicenseKey, CdrValidationResult]] = {}
    for key, result in results.items():
        if result.should_notify_state:
            compact, _, jurisdiction, _ = key
            to_notify.setdefault((compact, jurisdiction, result.outcome.reason.value), {})[key] = result

    failed_keys: set[LicenseKey] = set()
    for (compact, jurisdiction, reason), group in to_notify.items():
        try:
            config.email_service_client.send_cdr_validation_failure_email(
                compact=compact,
                jurisdiction=jurisdiction,
                reason=reason,
                licenses=[
                    CdrValidationFailedLicense(
                        provider_first_name=result.license.givenName,
                        provider_last_name=result.license.familyName,
                        provider_id=result.license.providerId,
                        license_type=result.license.licenseType,
                        rd_cred_id=result.license.rdCredId,
                        mismatched_fields=result.outcome.mismatched_fields,
                    )
                    for result in group.values()
                ],
            )
        except Exception as e:  # noqa: BLE001 broad-exception-caught
            # One state's failure must not stop the others from being told
            logger.error(
                'Failed to send CDR validation failure email',
                compact=compact,
                jurisdiction=jurisdiction,
                reason=reason,
                exc_info=e,
            )
            failed_keys.update(group)
    return failed_keys


def _get_licenses(keys: list[LicenseKey]) -> tuple[dict[LicenseKey, LicenseData], dict[LicenseKey, str]]:
    """
    Read all the licenses with as few requests as possible. Missing licenses are left out.

    :return: The licenses, and each one's dateOfUpdate exactly as stored (its version)
    """
    key_by_db_key: dict[tuple[str, str], LicenseKey] = {}
    for key in keys:
        compact, provider_id, jurisdiction, abbreviation = key
        db_key = (
            f'{compact}#PROVIDER#{provider_id}',
            f'{compact}#PROVIDER#license/{jurisdiction}/{abbreviation}#',
        )
        key_by_db_key[db_key] = key

    licenses: dict[LicenseKey, LicenseData] = {}
    versions: dict[LicenseKey, str] = {}
    db_keys = list(key_by_db_key)
    for start in range(0, len(db_keys), BATCH_GET_MAX_KEYS):
        pending = {
            config.provider_table_name: {
                'Keys': [
                    {'pk': _serializer.serialize(pk), 'sk': _serializer.serialize(sk)}
                    for pk, sk in db_keys[start : start + BATCH_GET_MAX_KEYS]
                ],
                'ConsistentRead': True,
            }
        }
        # DynamoDB may return some keys unprocessed under load
        while pending:
            response = config.dynamodb_client.batch_get_item(RequestItems=pending)
            for item in response['Responses'].get(config.provider_table_name, []):
                record = {name: _deserializer.deserialize(value) for name, value in item.items()}
                license_data = LicenseData.from_database_record(record)
                key = key_by_db_key[(record['pk'], record['sk'])]
                licenses[key] = license_data
                versions[key] = record['dateOfUpdate']
            pending = response.get('UnprocessedKeys') or {}
    return licenses, versions


class StoreResult(Enum):
    STORED = 'stored'
    # The license changed since it was read, so nothing was written and it must be validated again
    CHANGED = 'changed'
    # The license no longer exists, so nothing was written and there is nothing left to validate
    GONE = 'gone'


def _store_outcome(
    key: LicenseKey, outcome: CdrValidationOutcome, *, read_version: str | None, read_time: str
) -> StoreResult:
    """
    Record the outcome on the license, touching nothing else on the record.

    :param read_version: The license's dateOfUpdate when it was read for validation. The outcome is only stored if the
        license is still at that version, so a validation of data that has since been replaced is never stored.
    :param read_time: When the license was read for validation, as an ISO timestamp like cdrValidationDate. Storing a
        result changes cdrValidationDate but not dateOfUpdate, so the version alone would let two validations that
        read the same version store their results in either order. The outcome is only stored if no result was
        stored after this time, so the validation that finishes second is done again instead.
    :return: Whether the outcome was stored, the license changed in the meantime (and so must be validated again), or
        the license no longer exists (not an error: it cannot be validated and never will be).
    """
    values = {
        ':status': outcome.status.value,
        ':date': config.current_standard_datetime.isoformat(),
    }
    set_clauses = ['cdrValidationStatus = :status', 'cdrValidationDate = :date']
    remove_clauses = []
    if outcome.reason is not None:
        values[':reason'] = outcome.reason.value
        set_clauses.append('cdrValidationReason = :reason')
    else:
        remove_clauses.append('cdrValidationReason')
    if outcome.mismatched_fields:
        values[':fields'] = list(outcome.mismatched_fields)
        set_clauses.append('cdrValidationMismatchedFields = :fields')
    else:
        remove_clauses.append('cdrValidationMismatchedFields')

    update_expression = 'SET ' + ', '.join(set_clauses)
    if remove_clauses:
        update_expression += ' REMOVE ' + ', '.join(remove_clauses)

    compact, provider_id, jurisdiction, abbreviation = key
    try:
        config.provider_table.update_item(
            Key={
                'pk': f'{compact}#PROVIDER#{provider_id}',
                'sk': f'{compact}#PROVIDER#license/{jurisdiction}/{abbreviation}#',
            },
            UpdateExpression=update_expression,
            ExpressionAttributeValues={**values, ':read_version': read_version, ':read_time': read_time},
            # Never recreate a license that was removed (e.g. by an upload revert) while we were validating it, never
            # write a result for data that has since been replaced, and never replace a result that is newer than
            # the data this one was validated against
            ConditionExpression=(
                'attribute_exists(pk) AND dateOfUpdate = :read_version '
                'AND (attribute_not_exists(cdrValidationDate) OR cdrValidationDate <= :read_time)'
            ),
            ReturnValuesOnConditionCheckFailure='ALL_OLD',
        )
    except ClientError as e:
        if e.response['Error']['Code'] != 'ConditionalCheckFailedException':
            raise
        if 'Item' not in e.response:
            logger.info('License no longer exists, not storing CDR validation result')
            return StoreResult.GONE
        logger.info('License or its validation result changed while it was being validated, not storing CDR result')
        return StoreResult.CHANGED
    return StoreResult.STORED
