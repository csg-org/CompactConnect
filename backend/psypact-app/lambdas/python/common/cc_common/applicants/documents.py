"""Application document keys, section caps, and read-time download URLs.

The presign limits live in ``common_lambdas.document_upload``. This module applies
those uploads to one application section and turns stored keys into download URLs.
The documents call stores the key. A form save does not replace that list.
"""

from common_lambdas.exceptions import CCInvalidRequestException, CCNotFoundException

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


def document_key_prefix(
    compact: str,
    provider_id: str,
    application_id: str,
    section: str,
    application_type: str | None = None,
) -> str:
    """S3 prefix for one section of one application. The caller appends the object name."""
    prefix = (
        f'compact/{compact}/provider/{provider_id}/document-type/'
        f'{DOCUMENT_TYPE_KEY}/{application_id}/{section}/'
    )
    if application_type:
        return f'{prefix}{application_type}/'
    return prefix


def application_document_prefix(compact: str, provider_id: str, application_id: str) -> str:
    """Prefix that covers every section document for one application."""
    return (
        f'compact/{compact}/provider/{provider_id}/document-type/{DOCUMENT_TYPE_KEY}/{application_id}/'
    )


def count_section_documents(section: str, data: dict | None) -> int:
    """Count documents already stored on a section."""
    return len(_section_documents(section, data or {}))


def section_patch_with_documents(
    section: str,
    stored: dict | None,
    new_documents: list,
    application_type: str | None = None,
) -> dict:
    """Return the section fields that append ``new_documents`` to the stored list."""
    stored = stored or {}
    if section == SectionName.HOME_STATE.value:
        return {'applicationTypes': _home_state_with_documents(stored, new_documents, application_type)}
    field_name = _DOCUMENT_LIST_FIELDS[section]
    return {field_name: list(stored.get(field_name) or []) + list(new_documents)}


def retain_uploaded_documents(section: str, stored: dict | None, merged: dict, patch: dict) -> dict:
    """Put the stored file lists back after a form merge.

    The client does not attach files. Sending a file list, or replacing
    ``applicationTypes``, leaves the files that were already stored. Removing a
    home-state type that still has military documents is rejected.
    """
    stored = stored if isinstance(stored, dict) else {}
    if section == SectionName.CONDUCT_HISTORY.value:
        _restore_list(merged, stored, 'documents')
    elif section == SectionName.EDUCATION.value:
        _restore_list(merged, stored, 'transcripts')
    elif section == SectionName.HOME_STATE.value and ('applicationTypes' in patch or not patch):
        _restore_military_documents(merged, stored)
    return merged


def section_patch_without_document(stored_sections: dict, document_id: str) -> tuple[str, dict, str | None]:
    """Return the section name, the replacement list, and the stored key."""
    for raw_name, item in stored_sections.items():
        section = raw_name.value if hasattr(raw_name, 'value') else raw_name
        if section not in SECTION_DOCUMENT_LIMITS or not isinstance(item, dict):
            continue
        data = item.get('data') if isinstance(item.get('data'), dict) else {}
        removed = _without_document(section, data, document_id)
        if removed is not None:
            patch, key = removed
            return section, patch, key
    raise CCNotFoundException('Document not found')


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


def _home_state_with_documents(stored: dict, new_documents: list, application_type: str | None) -> list:
    if not application_type:
        raise CCInvalidRequestException('applicationType is required for homeState')
    types = []
    matched = False
    for entry in stored.get('applicationTypes') or []:
        if not isinstance(entry, dict):
            continue
        copied = dict(entry)
        if copied.get('applicationType') == application_type:
            copied['militaryDocuments'] = list(copied.get('militaryDocuments') or []) + list(new_documents)
            matched = True
        types.append(copied)
    if not matched:
        raise CCInvalidRequestException(
            f'Save the {application_type} home state application before uploading military documents'
        )
    return types


def _restore_list(merged: dict, stored: dict, field_name: str) -> None:
    if stored.get(field_name):
        merged[field_name] = stored[field_name]
    else:
        merged.pop(field_name, None)


def _restore_military_documents(merged: dict, stored: dict) -> None:
    stored_documents = {}
    for entry in stored.get('applicationTypes') or []:
        if not isinstance(entry, dict):
            continue
        documents = entry.get('militaryDocuments') or []
        application_type = entry.get('applicationType')
        if documents and application_type:
            stored_documents[application_type] = documents
    merged_types = merged.get('applicationTypes')
    if not isinstance(merged_types, list):
        if stored_documents:
            raise CCInvalidRequestException('Delete military documents before removing the home state application')
        return
    by_type = {}
    for entry in merged_types:
        if isinstance(entry, dict) and entry.get('applicationType'):
            entry.pop('militaryDocuments', None)
            by_type[entry['applicationType']] = entry
    for application_type, documents in stored_documents.items():
        entry = by_type.get(application_type)
        if entry is None:
            raise CCInvalidRequestException(
                f'Delete military documents before removing the {application_type} home state application'
            )
        entry['militaryDocuments'] = documents


def _without_document(section: str, data: dict, document_id: str):
    if section == SectionName.HOME_STATE.value:
        types = []
        removed_key = None
        found = False
        for entry in data.get('applicationTypes') or []:
            if not isinstance(entry, dict):
                continue
            copied = dict(entry)
            kept = []
            for document in copied.get('militaryDocuments') or []:
                if isinstance(document, dict) and document.get('documentId') == document_id and not found:
                    removed_key = document.get('s3Key')
                    found = True
                else:
                    kept.append(document)
            copied['militaryDocuments'] = kept
            types.append(copied)
        if not found:
            return None
        return {'applicationTypes': types}, removed_key
    field_name = _DOCUMENT_LIST_FIELDS[section]
    kept = []
    removed_key = None
    found = False
    for document in data.get(field_name) or []:
        if isinstance(document, dict) and document.get('documentId') == document_id and not found:
            removed_key = document.get('s3Key')
            found = True
        else:
            kept.append(document)
    if not found:
        return None
    return {field_name: kept}, removed_key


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
