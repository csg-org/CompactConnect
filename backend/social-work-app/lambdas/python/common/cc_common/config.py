import json
import logging
import os
from datetime import UTC, datetime, timedelta, timezone
from functools import cached_property

import boto3
from aws_lambda_powertools import Metrics
from aws_lambda_powertools.logging import Logger
from botocore.config import Config as BotoConfig

from cc_common.email_service_client import EmailServiceClient

logging.basicConfig()
logger = Logger()
logger.setLevel(logging.DEBUG if os.environ.get('DEBUG', 'false').lower() == 'true' else logging.INFO)

metrics = Metrics(namespace='compact-connect', service='common')


class _Config:
    presigned_post_ttl_seconds = 3600
    default_page_size = 100

    @property
    def environment_region(self):
        """
        Returns the region name of the region the lambda is running in.
        """
        return os.environ['AWS_REGION']

    @property
    def opensearch_host_endpoint(self):
        """
        Returns the OpenSearch host endpoint for the domain.
        """
        return os.environ['OPENSEARCH_HOST_ENDPOINT']

    @cached_property
    def cognito_client(self):
        return boto3.client('cognito-idp')

    @cached_property
    def users_table(self):
        return boto3.resource('dynamodb').Table(self.users_table_name)

    @cached_property
    def s3_client(self):
        return boto3.client('s3', config=BotoConfig(signature_version='s3v4'))

    @cached_property
    def dynamodb_client(self):
        return boto3.client('dynamodb')

    @cached_property
    def data_client(self):
        from cc_common.data_model.data_client import DataClient

        return DataClient(self)

    @cached_property
    def compact_configuration_client(self):
        from cc_common.data_model.compact_configuration_client import CompactConfigurationClient

        return CompactConfigurationClient(self)

    def _populate_live_jurisdiction_cache(self) -> None:
        """Load live jurisdictions and their go-live timestamps in one read per compact.

        A value already stored on this instance is left in place, so a test override of the
        abbreviation list is not replaced when issuance dates are read.
        """
        need_abbreviations = 'live_compact_jurisdictions' not in self.__dict__
        need_dates = 'live_compact_jurisdiction_dates' not in self.__dict__
        if not need_abbreviations and not need_dates:
            return

        abbreviations: dict[str, list[str]] = {}
        live_dates: dict[str, dict[str, datetime]] = {}
        for compact in self.compacts:
            try:
                live_states = self.compact_configuration_client.get_live_configured_states(compact)
            except Exception:  # noqa: BLE001
                logger.error('Failed to load live jurisdictions', compact=compact)
                raise
            abbreviations[compact] = [state['postalAbbreviation'] for state in live_states]
            live_dates[compact] = {
                state['postalAbbreviation']: state['dateOfLive']
                for state in live_states
                if state.get('dateOfLive') is not None
            }

        if need_abbreviations:
            self.__dict__['live_compact_jurisdictions'] = abbreviations
        if need_dates:
            self.__dict__['live_compact_jurisdiction_dates'] = live_dates

    @cached_property
    def live_compact_jurisdictions(self) -> dict[str, list[str]]:
        """
        Cached mapping of compact -> list of member jurisdictions live in system (postal abbreviations).

        Fetched once per Lambda cold start, together with live_compact_jurisdiction_dates.
        Subsequent accesses return the cached value.
        """
        self._populate_live_jurisdiction_cache()
        return self.__dict__['live_compact_jurisdictions']

    @cached_property
    def live_compact_jurisdiction_dates(self) -> dict[str, dict[str, datetime]]:
        """
        Cached mapping of compact -> {postal abbreviation -> datetime the jurisdiction went live}.

        Loaded with live_compact_jurisdictions from the same compact configuration read.
        A jurisdiction that is live but has no recorded date is omitted.
        """
        self._populate_live_jurisdiction_cache()
        return self.__dict__['live_compact_jurisdiction_dates']

    @cached_property
    def user_client(self):
        from cc_common.data_model.user_client import UserClient

        return UserClient(self)

    @cached_property
    def compact_configuration_table(self):
        return boto3.resource('dynamodb').Table(self.compact_configuration_table_name)

    @cached_property
    def secrets_manager_client(self):
        return boto3.client('secretsmanager')

    @cached_property
    def events_client(self):
        return boto3.client('events', config=BotoConfig(retries={'mode': 'standard'}))

    @cached_property
    def license_preprocessing_queue(self):
        """
        Returns the SQS Queue resource for the license preprocessing queue.
        This allows for using the Queue's methods directly like send_messages.
        """
        return boto3.resource('sqs').Queue(self.license_preprocessing_queue_url)

    @cached_property
    def license_preprocessing_queue_url(self):
        return os.environ['LICENSE_PREPROCESSING_QUEUE_URL']

    @cached_property
    def event_bus_name(self):
        return os.environ['EVENT_BUS_NAME']

    @cached_property
    def provider_table(self):
        return boto3.resource('dynamodb').Table(self.provider_table_name)

    @cached_property
    def ssn_table(self):
        return boto3.resource('dynamodb').Table(self.ssn_table_name)

    @property
    def compact_configuration_table_name(self):
        return os.environ['COMPACT_CONFIGURATION_TABLE_NAME']

    @property
    def environment_name(self):
        return os.environ['ENVIRONMENT_NAME']

    @property
    def compacts(self):
        return json.loads(os.environ['COMPACTS'])

    @property
    def jurisdictions(self):
        return json.loads(os.environ['JURISDICTIONS'])

    @property
    def license_types(self):
        """
        Reshapes the new LICENSE_TYPES format into the previous format for backward compatibility.
        The new format is:
        {
            "socw": [
                {"abbreviation": "lcsw", "name": "licensed clinical social worker"},
                {"abbreviation": "lmsw", "name": "licensed master social worker"},
                {"abbreviation": "lbsw", "name": "licensed bachelors social worker"}
            ]
        }
        The returned format is:
        {
            "socw": [
                "licensed clinical social worker",
                "licensed master social worker",
                "licensed bachelors social worker"
            ]
        }
        """
        raw_license_types = json.loads(os.environ['LICENSE_TYPES'])
        return {compact: [lt['name'] for lt in license_types] for compact, license_types in raw_license_types.items()}

    @property
    def license_type_abbreviations(self):
        """
        Creates a lookup dictionary for license type abbreviations based on compact and full name.
        Returns a structure like:
        {
            "socw": {
                "licensed clinical social worker": "lcsw",
                "licensed master social worker": "lmsw",
                "licensed bachelors social worker": "lbsw"
            }
        }
        """
        raw_license_types = json.loads(os.environ['LICENSE_TYPES'])
        return {
            compact: {lt['name']: lt['abbreviation'] for lt in license_types}
            for compact, license_types in raw_license_types.items()
        }

    def license_types_for_compact(self, compact):
        return self.license_types[compact]

    def license_type_abbreviations_for_compact(self, compact):
        return self.license_type_abbreviations[compact]

    @property
    def provider_table_name(self):
        return os.environ['PROVIDER_TABLE_NAME']

    @property
    def ssn_table_name(self):
        return os.environ['SSN_TABLE_NAME']

    @property
    def fam_giv_mid_index_name(self):
        return os.environ['PROV_FAM_GIV_MID_INDEX_NAME']

    @property
    def date_of_update_index_name(self):
        return os.environ['PROV_DATE_OF_UPDATE_INDEX_NAME']

    @property
    def license_gsi_name(self):
        return os.environ['LICENSE_GSI_NAME']

    @property
    def invoice_month_index_name(self):
        return os.environ['INVOICE_MONTH_INDEX_NAME']

    @property
    def invoice_reports_bucket_name(self):
        return os.environ['INVOICE_REPORTS_BUCKET_NAME']

    @property
    def fee_per_license(self):
        return os.environ.get('FEE_PER_LICENSE', '20')

    @property
    def license_number_gsi_name(self):
        return os.environ['LICENSE_NUMBER_GSI_NAME']

    @property
    def ssn_index_name(self):
        return os.environ['SSN_INDEX_NAME']

    @property
    def bulk_bucket_name(self):
        return os.environ['BULK_BUCKET_NAME']

    @property
    def disaster_recovery_results_bucket_name(self):
        return os.environ['DISASTER_RECOVERY_RESULTS_BUCKET_NAME']

    @property
    def user_pool_id(self):
        """
        Return the user pool id of the staff user pool
        """
        return os.environ['USER_POOL_ID']

    @property
    def users_table_name(self):
        """
        Get the staff users table name
        """
        return os.environ['USERS_TABLE_NAME']

    @property
    def fam_giv_index_name(self):
        return os.environ['FAM_GIV_INDEX_NAME']

    @property
    def license_upload_date_index_name(self):
        return os.environ['LICENSE_UPLOAD_DATE_INDEX_NAME']

    @property
    def expiration_resolution_timezone(self):
        return timezone(offset=timedelta(hours=-4))

    @property
    def expiration_resolution_date(self):
        """
        This is the date used to determine if a license or privilege is expired.
        This is currently set to use the UTC-4 timezone. We anticipate that this may change in the future,
        so we have a configuration value for it.
        """
        # the astimezone method returns a new datetime object adjusted to the new timezone
        return self.current_standard_datetime.astimezone(self.expiration_resolution_timezone).date()

    @cached_property
    def data_events_table(self):
        return boto3.resource('dynamodb').Table(self.data_events_table_name)

    @property
    def data_events_table_name(self):
        return os.environ['DATA_EVENT_TABLE_NAME']

    @property
    def event_ttls(self):
        """
        Event type-specific TTLs
        """
        return {'license.validation-error': timedelta(days=90), 'license.ingest-failure': timedelta(days=90)}

    @property
    def default_event_ttl(self):
        """
        If we don't define a TTL specific for an event type, use this TTL
        """
        return timedelta(days=366)

    @property
    def current_standard_datetime(self):
        """
        Standardized way to get the current datetime with the microseconds stripped off.
        """
        return datetime.now(tz=UTC).replace(microsecond=0)

    @property
    def rate_limiting_table_name(self):
        return os.environ['RATE_LIMITING_TABLE_NAME']

    @property
    def rate_limiting_table(self):
        return boto3.resource('dynamodb').Table(self.rate_limiting_table_name)

    @property
    def event_state_table_name(self):
        return os.environ['EVENT_STATE_TABLE_NAME']

    @property
    def event_state_table(self):
        return boto3.resource('dynamodb').Table(self.event_state_table_name)

    @cached_property
    def event_state_client(self):
        from cc_common.event_state_client import EventStateClient

        return EventStateClient(self)

    @cached_property
    def allowed_origins(self):
        return json.loads(os.environ['ALLOWED_ORIGINS'])

    @cached_property
    def lambda_client(self):
        return boto3.client('lambda')

    @property
    def email_notification_service_lambda_name(self):
        return os.environ['EMAIL_NOTIFICATION_SERVICE_LAMBDA_NAME']

    @cached_property
    def email_service_client(self):
        return EmailServiceClient(
            lambda_client=self.lambda_client,
            email_notification_service_lambda_name=self.email_notification_service_lambda_name,
            logger=logger,
        )

    @cached_property
    def event_bus_client(self):
        from cc_common.event_bus_client import EventBusClient

        return EventBusClient()

    @property
    def api_base_url(self):
        """
        Return the API base URL for constructing provider UI URLs.
        Used by the state API to generate providerUIUrl in responses.
        """
        return os.environ['API_BASE_URL']

    @property
    def signature_max_clock_skew_seconds(self):
        return 60


config = _Config()
