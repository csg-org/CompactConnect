#!/usr/bin/env python3
"""Upload and end a military affiliation for a provider this run creates.

Military audit is not a PSYPACT route. Ending an affiliation removes militaryStatus
from the provider record, which is the data-client behavior this app runs.
"""

import time
from datetime import datetime
from pathlib import Path

import requests
from provider_fixture import disposable_provider
from smoke_common import (
    SmokeTestFailureException,
    get_api_base_url,
    get_provider_user_auth_headers_cached,
    load_smoke_test_env,
    logger,
)

_PDF = Path(__file__).resolve().parents[1] / 'resources' / 'test_files' / 'military_affiliation.pdf'


def test_military_affiliation_upload():
    """POST a military affiliation, upload the PDF, and confirm the record is active."""
    headers = get_provider_user_auth_headers_cached()
    post_body = {
        'fileNames': ['military_affiliation.pdf'],
        'affiliationType': 'militaryMember',
    }
    post_api_response = requests.post(
        url=get_api_base_url() + '/v1/provider-users/me/military-affiliation',
        headers=headers,
        json=post_body,
        timeout=10,
    )
    if post_api_response.status_code != 200:
        raise SmokeTestFailureException(
            f'Failed to POST military affiliations record. Response: {post_api_response.json()}'
        )
    logger.info('Successfully called POST military affiliation endpoint.')

    post_api_response_json = post_api_response.json()
    with _PDF.open('rb') as test_file:
        files = {'file': (test_file.name, test_file)}
        pre_signed_url = post_api_response_json['documentUploadFields'][0]['url']
        pre_signed_fields = post_api_response_json['documentUploadFields'][0]['fields']
        s3_upload_response = requests.post(pre_signed_url, files=files, data=pre_signed_fields, timeout=10)
        if s3_upload_response.status_code != 204:
            raise SmokeTestFailureException(f'Failed to upload test file to S3. Response: {s3_upload_response.text}')
    logger.info('Successfully uploaded test file to S3')

    time.sleep(10)

    get_provider_data_response = requests.get(get_api_base_url() + '/v1/provider-users/me', headers=headers, timeout=10)
    if get_provider_data_response.status_code != 200:
        raise SmokeTestFailureException(f'Failed to GET provider data. Response: {get_provider_data_response.json()}')

    provider_data = get_provider_data_response.json()
    if provider_data.get('militaryStatus') != 'tentative':
        raise SmokeTestFailureException(
            f'Military status is not tentative. Status: {provider_data.get("militaryStatus")}'
        )
    if provider_data.get('militaryStatusNote') != '':
        raise SmokeTestFailureException(
            f'Military status note is not empty. Note: {provider_data.get("militaryStatusNote")}'
        )

    military_affiliations = provider_data.get('militaryAffiliations')
    if not military_affiliations:
        raise SmokeTestFailureException('No military affiliations found in provider data')
    matching_military_affiliation = max(
        military_affiliations, key=lambda ma: datetime.fromisoformat(ma['dateOfUpload'])
    )
    if matching_military_affiliation['status'] != 'active':
        raise SmokeTestFailureException(
            f'Military affiliation record is not active. Status: {matching_military_affiliation["status"]}'
        )
    logger.info('Successfully added military affiliation record')


def test_military_affiliation_patch_update():
    """PATCH the affiliation to inactive and confirm the provider status fields are removed."""
    headers = get_provider_user_auth_headers_cached()
    patch_api_response = requests.patch(
        url=get_api_base_url() + '/v1/provider-users/me/military-affiliation',
        headers=headers,
        json={'status': 'inactive'},
        timeout=10,
    )
    if patch_api_response.status_code != 200:
        raise SmokeTestFailureException(
            f'Failed to PATCH military affiliations record. Response: {patch_api_response.json()}'
        )

    get_provider_data_response = requests.get(get_api_base_url() + '/v1/provider-users/me', headers=headers, timeout=10)
    if get_provider_data_response.status_code != 200:
        raise SmokeTestFailureException(f'Failed to GET provider data. Response: {get_provider_data_response.json()}')

    provider_data = get_provider_data_response.json()
    military_affiliations = provider_data.get('militaryAffiliations')
    if not military_affiliations or not all(ma['status'] == 'inactive' for ma in military_affiliations):
        raise SmokeTestFailureException(f'Not all military affiliation records are inactive: {military_affiliations}')
    # Ending an affiliation removes the stored field. The response schema then fills notApplicable.
    if provider_data.get('militaryStatus') not in (None, 'notApplicable'):
        raise SmokeTestFailureException(
            f'Military status was not removed. Status: {provider_data.get("militaryStatus")}'
        )
    if provider_data.get('militaryStatusNote') not in (None, ''):
        raise SmokeTestFailureException(
            f'Military status note was not removed. Note: {provider_data.get("militaryStatusNote")}'
        )
    logger.info('Successfully ended military affiliation')


if __name__ == '__main__':
    load_smoke_test_env()
    with disposable_provider('military-affiliation'):
        test_military_affiliation_upload()
        test_military_affiliation_patch_update()
        logger.info('Military affiliation smoke tests passed')
