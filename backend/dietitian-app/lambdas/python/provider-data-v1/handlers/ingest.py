import json
from copy import deepcopy

from aws_lambda_powertools.metrics import MetricUnit
from boto3.dynamodb.types import TypeSerializer
from cc_common.config import config, logger, metrics
from cc_common.data_model.provider_record_util import ProviderRecordType, ProviderRecordUtility
from cc_common.data_model.schema import LicenseRecordSchema
from cc_common.data_model.schema.common import ActiveInactiveStatus, UpdateCategory
from cc_common.data_model.schema.data_event.api import CdrValidationTrigger
from cc_common.data_model.schema.license import LicenseData
from cc_common.data_model.schema.license.ingest import LicenseIngestSchema
from cc_common.data_model.schema.license.record import (
    CDR_VALIDATION_RESULT_FIELDS,
    SYSTEM_OWNED_LICENSE_FIELDS,
    LicenseUpdateRecordSchema,
)
from cc_common.data_model.schema.provider import ProviderData
from cc_common.event_batch_writer import EventBatchWriter
from cc_common.exceptions import CCInternalException, CCNotFoundException
from cc_common.utils import sqs_handler

license_schema = LicenseIngestSchema()
license_update_schema = LicenseUpdateRecordSchema()

# Keys on a license record that are not part of the state-supplied license data, so a difference in one is
# not a change to the license itself and does not belong in a licenseUpdate record:
#   - dateOfUpdate is stamped on every write.
#   - licenseStatus / compactEligibility are calculated when a record is loaded (see
#     LicenseRecordSchema._calculate_statuses) and are stripped again before it is written, so they follow
#     whatever else changed rather than being a change in their own right.
#   - the system-owned fields are copied from the existing record onto the new one before this comparison
#     runs, so they cannot differ here.
NON_LICENSE_DATA_KEYS = SYSTEM_OWNED_LICENSE_FIELDS | {'dateOfUpdate', 'licenseStatus', 'compactEligibility'}

# License fields the external CDR service compares against (plus the fields that control whether it is consulted).
# A license upload that changes none of these, and is not an issuance, renewal or SSN correction, cannot change the
# outcome of a validation, so it does not trigger one.
CDR_VALIDATION_RELEVANT_KEYS = frozenset(
    {'givenName', 'familyName', 'dateOfBirth', 'rdCredId', 'alternateValidationPath'}
)

# Custom metrics tracking how often states rely on the previousSSN last-resort correction feature, split by
# whether the correction fully migrated the practitioner (old provider had no other licenses), only partially
# migrated them (other licenses remained on the old provider id), or found nothing to migrate (spurious
# previousSSN or an already-migrated replay). Each is alarmed on separately in the CDK stack.
SSN_CORRECTION_FULL_MIGRATION_METRIC = 'ssn-correction-full-migration'
SSN_CORRECTION_PARTIAL_MIGRATION_METRIC = 'ssn-correction-partial-migration'
SSN_CORRECTION_NO_MIGRATION_METRIC = 'ssn-correction-no-migration'


@sqs_handler
def preprocess_license_ingest(message: dict):
    """
    Preprocess license data to remove SSN before sending to the event bus.
    This reduces the attack surface by ensuring full SSNs don't reach the event bus.

    For each message:
    1. Extract the SSN (and previousSSN, if the upload is an SSN correction)
    2. Get or create the provider ID using the SSN
    3. Replace the full SSN with just the last 4 digits
    4. If a previousSSN resolves to a different provider id, forward that id as previousProviderId
    5. Send the modified message to the event bus
    """

    # Extract necessary fields
    compact = message['compact']
    jurisdiction = message['jurisdiction']
    ssn = message.pop('ssn')  # Remove SSN from the detail
    # Remove previousSSN (if present) from the detail; it must never reach the event bus
    previous_ssn = message.pop('previousSSN', None)

    with logger.append_context_keys(compact=compact, jurisdiction=jurisdiction):
        try:
            # Get or create provider ID using the SSN and add it to the message_body
            provider_id = config.data_client.get_or_create_provider_id(compact=compact, ssn=ssn)
            message['providerId'] = provider_id

            # Add the last 4 digits of SSN to the detail
            message['ssnLastFour'] = ssn[-4:]

            if previous_ssn is not None and previous_ssn != ssn:
                # The state is correcting a previously-uploaded SSN. Resolve the previous SSN to its provider id
                # so the ingest handler (which has no SSN access) can migrate that provider's records. If the
                # previous SSN was never uploaded, this creates a mapping that simply resolves to a provider with
                # no records, which the ingest handler treats as a no-op.
                previous_provider_id = config.data_client.get_or_create_provider_id(compact=compact, ssn=previous_ssn)
                if previous_provider_id != provider_id:
                    message['previousProviderId'] = previous_provider_id
                    logger.info(
                        'SSN correction detected; forwarding previous provider id',
                        new_provider_id=provider_id,
                        previous_provider_id=previous_provider_id,
                    )

            # delete the ssn values from memory so they can be cleaned up as soon as we are done with them
            del ssn
            del previous_ssn

            # Send the sanitized license data to the event bus
            with logger.append_context_keys(provider_id=provider_id):
                logger.info('Sending preprocessed license data to event bus')

                config.events_client.put_events(
                    Entries=[
                        {
                            'Source': 'org.compactconnect.provider-data',
                            'DetailType': 'license.ingest',
                            'Detail': json.dumps(message),
                            'EventBusName': config.event_bus_name,
                        }
                    ]
                )
        except Exception as e:  # noqa: BLE001 broad-exception-caught
            logger.error(f'Error preprocessing license data: {str(e)}', exc_info=True)
            # Send an ingest failure event
            config.events_client.put_events(
                Entries=[
                    {
                        'Source': 'org.compactconnect.provider-data',
                        'DetailType': 'license.ingest-failure',
                        'Detail': json.dumps(
                            {
                                'eventTime': message.get('eventTime', config.current_standard_datetime.isoformat()),
                                'compact': compact,
                                'jurisdiction': jurisdiction,
                                'errors': [f'Error preprocessing license data: {str(e)}'],
                            }
                        ),
                        'EventBusName': config.event_bus_name,
                    }
                ]
            )
            # raise the exception so SQS will retry the message again
            raise e


@sqs_handler
def ingest_license_message(message: dict):
    """For each message, validate the license data and persist it in the database"""
    # We're not using the event time here, currently, so we'll discard it
    message['detail'].pop('eventTime')

    # This schema load will transform the 'licenseStatus' and 'compactEligibility' fields to
    # 'jurisdictionUploadedLicenseStatus' and 'jurisdictionUploadedCompactEligibility' for internal references, and
    # will also validate the data.
    license_ingest_message = license_schema.load(message['detail'])

    compact = license_ingest_message['compact']
    jurisdiction = license_ingest_message['jurisdiction']
    provider_id = license_ingest_message['providerId']
    # Transient migration routing data set by the preprocessor for SSN corrections; must never be persisted
    previous_provider_id = license_ingest_message.pop('previousProviderId', None)

    with logger.append_context_keys(compact=compact, jurisdiction=jurisdiction):
        with logger.append_context_keys(provider_id=provider_id):
            logger.info('Ingesting license data')

            if previous_provider_id is not None and previous_provider_id != provider_id:
                # The state corrected this practitioner's SSN: move the records uploaded under the
                # incorrect SSN's provider id over to this one before the normal license write below
                _perform_ssn_correction_migration(
                    compact=compact,
                    previous_provider_id=str(previous_provider_id),
                    new_provider_id=str(provider_id),
                    jurisdiction=jurisdiction,
                    license_type=license_ingest_message['licenseType'],
                    new_ssn_last_four=license_ingest_message['ssnLastFour'],
                )

            # Start preparing our db transactions
            data_events = []
            ssn_correction = previous_provider_id is not None and previous_provider_id != provider_id

            license_record_schema = LicenseRecordSchema()
            dumped_license = license_record_schema.dumps(license_ingest_message)

            del license_ingest_message

            # We fully JSON serialize then load again so that we have a completely independent copy of the data
            posted_license_record = license_record_schema.load(json.loads(dumped_license))

            dynamo_transactions = []

            home_jurisdiction = None
            try:
                provider_data = config.data_client.get_provider(
                    compact=compact,
                    provider_id=provider_id,
                    detail=True,
                    consistent_read=True,
                )
                provider_records = provider_data['items']
                license_records = ProviderRecordUtility.get_records_of_type(
                    provider_records,
                    ProviderRecordType.LICENSE,
                )
                licenses_organized = {}
                for record in license_records:
                    licenses_organized.setdefault(record['jurisdiction'], {})
                    licenses_organized[record['jurisdiction']][record['licenseType']] = record

                # Get all privilege jurisdictions, directly from privilege records
                privilege_records = ProviderRecordUtility.get_records_of_type(
                    provider_records,
                    ProviderRecordType.PRIVILEGE,
                )

                # Get the home jurisdiction selection, if it exists
                current_provider_record = ProviderData.create_new(
                    ProviderRecordUtility.get_provider_record(provider_records)
                )
                home_jurisdiction = current_provider_record.currentHomeJurisdiction

            except CCNotFoundException:
                licenses_organized = {}
                privilege_records = []
                current_provider_record = None

            # Set (or replace) the posted license for its jurisdiction
            existing_license = licenses_organized.get(posted_license_record['jurisdiction'], {}).get(
                posted_license_record['licenseType']
            )
            if existing_license is not None:
                # The write below replaces the whole license record, so any field the upload cannot carry
                # would be dropped. Carry the system-owned fields (encumbrance / investigation status set
                # by actions within CompactConnect, and the firstUploadDate behind the license upload date
                # GSI) forward from the existing record. This happens before the update record is built, so
                # the recorded history reflects what is actually written.
                for field in SYSTEM_OWNED_LICENSE_FIELDS:
                    if existing_license.get(field) is not None:
                        posted_license_record[field] = existing_license[field]
                # licenseStatus and compactEligibility were calculated when this record was loaded,
                # before the encumbrance above was carried onto it. Round-trip through the schema so the
                # derived values reflect it - find_best_license reads them when choosing which license
                # represents the practitioner.
                posted_license_record = license_record_schema.load(
                    json.loads(license_record_schema.dumps(deepcopy(posted_license_record)))
                )
                _process_license_update(
                    existing_license=existing_license,
                    new_license=posted_license_record,
                    dynamo_transactions=dynamo_transactions,
                    data_events=data_events,
                )
            else:
                # If this is the first time creating the license record,
                # set the firstUploadDate to the current time for license upload date GSI tracking
                posted_license_record['firstUploadDate'] = config.current_standard_datetime

            cdr_trigger = _get_cdr_validation_trigger(
                existing_license=existing_license,
                new_license=posted_license_record,
                ssn_correction=ssn_correction,
            )
            if cdr_trigger is not None:
                logger.info('Requesting CDR validation of license', trigger=cdr_trigger.value)
                # Drop the old result in the same write. A license with no result is validated on its next upload even
                # if nothing changed, so a request that is lost after the write (including on retry) is made again.
                for field in CDR_VALIDATION_RESULT_FIELDS:
                    posted_license_record.pop(field, None)
                data_events.append(
                    config.event_bus_client.generate_cdr_validation_requested_event(
                        source='org.compactconnect.provider-data',
                        compact=compact,
                        jurisdiction=posted_license_record['jurisdiction'],
                        provider_id=provider_id,
                        license_type_abbreviation=config.license_type_abbreviations[compact][
                            posted_license_record['licenseType']
                        ],
                        trigger=cdr_trigger,
                    )
                )

            # write the record to the table to reflect the latest values from the upload
            license_data = LicenseData.create_new(deepcopy(posted_license_record))
            dynamo_transactions.append(
                {
                    'Put': {
                        'TableName': config.provider_table_name,
                        'Item': TypeSerializer().serialize(license_data.serialize_to_database_record())['M'],
                    }
                }
            )

            licenses_organized.setdefault(posted_license_record['jurisdiction'], {})
            licenses_organized[posted_license_record['jurisdiction']][posted_license_record['licenseType']] = (
                posted_license_record
            )
            licenses_flattened = [
                license_record
                for jurisdiction_licenses in licenses_organized.values()
                for license_record in jurisdiction_licenses.values()
            ]

            best_license = ProviderRecordUtility.find_best_license(
                license_records=licenses_flattened,
                home_jurisdiction=home_jurisdiction,
            )

            if best_license is posted_license_record:
                logger.info('Updating provider data')

                provider_record = ProviderRecordUtility.populate_provider_record(
                    current_provider_record=current_provider_record,
                    license_record=posted_license_record,
                    privilege_records=privilege_records,
                )
                # Update our provider data
                dynamo_transactions.append(
                    {
                        'Put': {
                            'TableName': config.provider_table_name,
                            'Item': TypeSerializer().serialize(provider_record.serialize_to_database_record())['M'],
                        }
                    }
                )

            # Write the records together as a transaction that succeeds or fails as one, to ensure consistency
            config.dynamodb_client.transact_write_items(TransactItems=dynamo_transactions)
            # We'll save our events until after the transaction is written, to ensure consistency
            with EventBatchWriter(config.events_client) as event_writer:
                for event in data_events:
                    event_writer.put_event(Entry=event)
            if cdr_trigger is not None and event_writer.failed_entry_count > 0:
                # Retry the message, which will request the validation again
                raise CCInternalException('Failed to publish license events, including a CDR validation request')


def _get_cdr_validation_trigger(
    *, existing_license: dict | None, new_license: dict, ssn_correction: bool
) -> CdrValidationTrigger | None:
    """
    Determine whether this license upload requires the license to be validated against the external CDR service,
    and if so, why. Returns None when nothing that could change the validation outcome was uploaded and the license
    already has a validation result.
    """
    if ssn_correction:
        return CdrValidationTrigger.SSN_CORRECTION
    if existing_license is None:
        return CdrValidationTrigger.ISSUANCE
    if new_license['dateOfExpiration'] > existing_license['dateOfExpiration']:
        return CdrValidationTrigger.RENEWAL
    if any(new_license.get(key) != existing_license.get(key) for key in CDR_VALIDATION_RELEVANT_KEYS):
        return CdrValidationTrigger.LICENSE_UPDATE
    if not existing_license.get('cdrValidationStatus'):
        # Nothing about this upload changes the outcome, but the license has never been validated. That is the case
        # for a license uploaded before validation existed, and for one whose request was lost (e.g. the event bus
        # was unavailable after the upload was committed, so a retry sees an upload that changes nothing).
        return CdrValidationTrigger.LICENSE_UPDATE
    return None


def _process_license_update(*, existing_license: dict, new_license: dict, dynamo_transactions: list, data_events: list):
    """
    Examine the differences between existing_license and new_license, categorize the change, and add
    a licenseUpdate record to the transaction if appropriate.
    :param dict existing_license: The existing license record
    :param dict new_license: The newly-uploaded license record
    :param list dynamo_transactions: The dynamodb transaction array to append records to
    """
    updated_values = {
        key: value
        for key, value in new_license.items()
        if key not in NON_LICENSE_DATA_KEYS and (key not in existing_license.keys() or value != existing_license[key])
    }
    # Any field the state sent before and left out of this upload is considered removed
    removed_values = existing_license.keys() - new_license.keys() - NON_LICENSE_DATA_KEYS
    if not updated_values and not removed_values:
        logger.info('No changes detected for this license.')
        return

    # Categorize the update
    update_record = _populate_update_record(
        existing_license=existing_license, updated_values=updated_values, removed_values=removed_values
    )
    # We'll fire off events for updates of particular importance
    if update_record['updateType'] == UpdateCategory.DEACTIVATION:
        # Only publish license deactivation event if the license is not expired.
        # Expired licenses are handled separately, and we want to distinguish between
        # jurisdiction deactivation vs natural expiration
        is_expired = new_license['dateOfExpiration'] < config.expiration_resolution_date

        if not is_expired:
            logger.info(
                'License is not expired, but is set to inactive. Publishing license deactivation event.',
                date_of_expiration=new_license['dateOfExpiration'],
            )
            # Use EventBusClient to generate the event
            license_deactivation_event = config.event_bus_client.generate_license_deactivation_event(
                source='org.compactconnect.provider-data',
                compact=existing_license['compact'],
                jurisdiction=existing_license['jurisdiction'],
                provider_id=existing_license['providerId'],
                license_type=existing_license['licenseType'],
            )
            data_events.append(license_deactivation_event)
        else:
            logger.info(
                'License is expired, skipping license deactivation event.',
                date_of_expiration=new_license['dateOfExpiration'],
            )

    dynamo_transactions.append(
        {'Put': {'TableName': config.provider_table_name, 'Item': TypeSerializer().serialize(update_record)['M']}}
    )


def _populate_update_record(*, existing_license: dict, updated_values: dict, removed_values: dict) -> dict:
    """
    Categorize the update between existing and new license records.
    :param dict existing_license: The existing license record
    :param dict updated_values: Values that have been updated as part of the new upload
    :param dict removed_values: Values that have been removed as part of the new upload
    :return: The license update record to be stored to track changes.
    """
    logger.info(
        'Processing license update',
        provider_id=existing_license['providerId'],
        compact=existing_license['compact'],
        jurisdiction=existing_license['jurisdiction'],
    )
    update_type = None
    # if expiration date moves forward, it's a renewal
    # previously we checked for both dateOfExpiration and dateOfRenewal, but the dateOfRenewal was made optional
    # for states, so we now only check for dateOfExpiration to see if the date has been extended
    if (
        'dateOfExpiration' in updated_values
        and updated_values['dateOfExpiration'] > existing_license['dateOfExpiration']
    ):
        update_type = UpdateCategory.RENEWAL
        logger.info('License renewal detected - expiration date extended')
    # if the license status is set to inactive, it's a deactivation, and this status is higher priority to
    # store than a renewal
    if updated_values.get('jurisdictionUploadedLicenseStatus') == ActiveInactiveStatus.INACTIVE:
        update_type = UpdateCategory.DEACTIVATION
        logger.info('License deactivation detected')
    if update_type is None:
        update_type = UpdateCategory.LICENSE_UPLOAD_UPDATE_OTHER
        logger.info('License update detected')

    now = config.current_standard_datetime

    return license_update_schema.dump(
        {
            'type': ProviderRecordType.LICENSE_UPDATE,
            'updateType': update_type,
            'providerId': existing_license['providerId'],
            'compact': existing_license['compact'],
            'jurisdiction': existing_license['jurisdiction'],
            'licenseType': existing_license['licenseType'],
            'createDate': now,
            'effectiveDate': now,
            'uploadDate': now,  # Track when this update was created during upload
            'previous': existing_license,
            'updatedValues': updated_values,
            # We'll only include the removed values field if there are some
            **({'removedValues': sorted(removed_values)} if removed_values else {}),
        }
    )


def _perform_ssn_correction_migration(
    *,
    compact: str,
    previous_provider_id: str,
    new_provider_id: str,
    jurisdiction: str,
    license_type: str,
    new_ssn_last_four: str,
):
    """
    Orchestrate the migration of a practitioner's records after a state corrected the SSN on a license upload.

    The data client performs the DynamoDB migration and the S3 document move together; on a full migration the
    old Cognito user deletion and re-registration email follow here. A concurrency conflict inside the
    migration raises, letting SQS redeliver the message after the visibility timeout.
    """
    # These three identifiers are passed to every log call below *in addition to* being set on the
    # surrounding context, which is deliberate rather than redundant. A migration is the one operation that
    # moves a practitioner's records between two provider ids, and reconstructing what happened afterwards
    # in cloudwatch depends on being able to search these lines by either id.
    migration_log_fields = {
        'previous_provider_id': previous_provider_id,
        'new_provider_id': new_provider_id,
        'license_type': license_type,
    }
    with logger.append_context_keys(**migration_log_fields):
        logger.info('Performing SSN correction migration', **migration_log_fields)

        result = config.data_client.migrate_provider_for_ssn_correction(
            compact=compact,
            previous_provider_id=previous_provider_id,
            new_provider_id=new_provider_id,
            jurisdiction=jurisdiction,
            license_type=license_type,
            new_ssn_last_four=new_ssn_last_four,
        )
        if not result.migration_performed:
            logger.info(
                'No records to migrate for previous provider id; proceeding with normal ingest',
                **migration_log_fields,
            )
            metrics.add_metric(name=SSN_CORRECTION_NO_MIGRATION_METRIC, unit=MetricUnit.Count, value=1)
            return

        if result.full_migration:
            logger.info('SSN correction resulted in a full migration', **migration_log_fields)
            metrics.add_metric(name=SSN_CORRECTION_FULL_MIGRATION_METRIC, unit=MetricUnit.Count, value=1)
        else:
            logger.info('SSN correction resulted in a partial migration', **migration_log_fields)
            metrics.add_metric(name=SSN_CORRECTION_PARTIAL_MIGRATION_METRIC, unit=MetricUnit.Count, value=1)

        if result.full_migration and result.old_provider_registered_email is not None:
            _delete_old_cognito_user_and_send_reregistration_email(
                compact=compact,
                old_registered_email=result.old_provider_registered_email,
            )


def _delete_old_cognito_user_and_send_reregistration_email(*, compact: str, old_registered_email: str):
    """Delete the old provider's Cognito user and email the practitioner to re-register.

    The email is only sent when a user was actually deleted in this run, so an SQS retry of a
    partially-completed migration does not send a duplicate notification.
    """
    try:
        config.cognito_client.admin_delete_user(
            UserPoolId=config.provider_user_pool_id,
            Username=old_registered_email,
        )
    except config.cognito_client.exceptions.UserNotFoundException:
        logger.info('Old Cognito user not found (already deleted); skipping re-registration email')
        return

    logger.info('Deleted old Cognito user after SSN correction; sending re-registration email')
    try:
        config.email_service_client.send_provider_ssn_correction_reregistration_email(
            compact=compact,
            provider_email=old_registered_email,
        )
    except Exception as e:  # noqa: BLE001 - best-effort notification. Should not cause batch to fail.
        logger.error('Failed to send re-registration email after SSN correction migration', error=str(e))
