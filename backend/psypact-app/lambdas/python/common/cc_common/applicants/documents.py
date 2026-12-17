"""Application document keys, section caps, and read-time download URLs.

The presign limits live in ``common_lambdas.document_upload``. This module applies
those uploads to one application section and turns stored keys into download URLs.
"""

from common_lambdas.exceptions import CCInvalidRequestException

from cc_common.applicants.application_state import SectionName
from cc_common.applicants.schema.api import assemble_application_response

DOCUMENT_TYPE_KEY = 'application-documents'
DOWNLOAD_URL_EXPIRES_SECONDS = 7200
SECTION_DOCUMENT_LIMITS = {
    SectionName.CONDUCT_HISTORY.value: 10,
    SectionName.HOME_STATE.value: 10,
    SectionName.EDUCATION.value: 10,
}
_DOCUMENT_LIST_FIELDS = {
    SectionName.CONDUCT_HISTORY.value: 'documents',
    SectionName.EDUCATION.value: 'transcripts',
}


def document_key_prefix(compact: str, provider_id: str, application_id: str, section: str) -> str:
    """S3 prefix for one section of one application. The caller appends the object name."""
    return (
        f'compact/{compact}/provider/{provider_id}/document-type/'
        f'{DOCUMENT_TYPE_KEY}/{application_id}/{section}/'
    )


def application_document_prefix(compact: str, provider_id: str, application_id: str) -> str:
    """Prefix that covers every section document for one application."""
    return (
        f'compact/{compact}/provider/{provider_id}/document-type/{DOCUMENT_TYPE_KEY}/{application_id}/'
    )


def count_section_documents(section: str, data: dict | None) -> int:
    """Count documents already stored on a section."""
    return len(_section_documents(section, data or {}))


def validate_patched_documents(
    compact: str,
    provider_id: str,
    application_id: str,
    sections: dict,
    stored_sections: dict,
) -> None:
    """Reject a patch that exceeds a section cap or points at another prefix."""
    for raw_name, patch in sections.items():
        section = raw_name.value if hasattr(raw_name, 'value') else raw_name
        if section not in SECTION_DOCUMENT_LIMITS or not isinstance(patch, dict):
            continue
        stored = _stored_data(stored_sections, section)
        count = count_section_documents(section, _resulting_data(section, stored, patch))
        limit = SECTION_DOCUMENT_LIMITS[section]
        if count > limit:
            raise CCInvalidRequestException(f'{section} accepts at most {limit} documents')
        prefix = document_key_prefix(compact, provider_id, application_id, section)
        for document in _patched_documents(section, patch):
            key = document.get('s3Key') if isinstance(document, dict) else None
            if not isinstance(key, str) or not key.startswith(prefix):
                raise CCInvalidRequestException(f'Document key is outside the {section} section')


def response_from_snapshot(snapshot, *, response_schema=None) -> dict:
    """Build an application response and replace stored keys with download URLs."""
    section_items = [item for item in snapshot.sections.values() if item]
    _attach_download_uris(snapshot.application, section_items)
    return assemble_application_response(
        snapshot.application,
        section_items,
        response_schema=response_schema,
        attestations=snapshot.attestations,
    )


def _attach_download_uris(application: dict, section_items: list[dict]) -> None:
    compact = application.get('compact')
    provider_id = application.get('providerId')
    application_id = application.get('applicationId') or application.get('id')
    if not compact or not provider_id or not application_id:
        return
    prefix = application_document_prefix(compact, provider_id, application_id)
    for item in section_items:
        data = item.get('data') if isinstance(item, dict) else None
        if isinstance(data, dict):
            _replace_in_data(data, prefix)


def _replace_in_data(data: dict, prefix: str) -> None:
    _replace_documents(data.get('documents'), prefix)
    _replace_documents(data.get('transcripts'), prefix)
    for entry in data.get('applicationTypes') or []:
        if isinstance(entry, dict):
            _replace_documents(entry.get('militaryDocuments'), prefix)


def _replace_documents(documents, prefix: str) -> None:
    if not isinstance(documents, list):
        return
    for document in documents:
        if not isinstance(document, dict):
            continue
        key = document.get('s3Key')
        if isinstance(key, str) and key.startswith(prefix):
            document['downloadUri'] = _presign_get(key)
        document.pop('s3Key', None)


def _presign_get(key: str) -> str:
    from common_lambdas import config as config_module

    return config_module.config.s3_client.generate_presigned_url(
        'get_object',
        Params={'Bucket': config_module.config.provider_user_bucket_name, 'Key': key},
        ExpiresIn=DOWNLOAD_URL_EXPIRES_SECONDS,
    )


def _stored_data(stored_sections: dict, section: str) -> dict:
    for key, item in stored_sections.items():
        name = key.value if hasattr(key, 'value') else key
        if name == section and isinstance(item, dict):
            data = item.get('data')
            return data if isinstance(data, dict) else {}
    return {}


def _resulting_data(section: str, stored: dict, patch: dict) -> dict:
    if section == SectionName.HOME_STATE.value:
        if 'applicationTypes' in patch:
            return {'applicationTypes': patch.get('applicationTypes')}
        return stored
    field_name = _DOCUMENT_LIST_FIELDS[section]
    if field_name in patch:
        return {field_name: patch.get(field_name)}
    return stored


def _section_documents(section: str, data: dict) -> list:
    if section == SectionName.HOME_STATE.value:
        documents = []
        for entry in data.get('applicationTypes') or []:
            if isinstance(entry, dict):
                documents.extend(entry.get('militaryDocuments') or [])
        return documents
    field_name = _DOCUMENT_LIST_FIELDS.get(section)
    if field_name is None:
        return []
    return list(data.get(field_name) or [])


def _patched_documents(section: str, patch: dict) -> list:
    if section == SectionName.HOME_STATE.value:
        if 'applicationTypes' not in patch:
            return []
        return _section_documents(section, {'applicationTypes': patch.get('applicationTypes')})
    field_name = _DOCUMENT_LIST_FIELDS[section]
    if field_name not in patch:
        return []
    return list(patch.get(field_name) or [])
