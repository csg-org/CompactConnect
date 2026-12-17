# Copied from backend/compact-connect/lambdas/python/common/cc_common/document_upload.py
"""Shared limits for a presigned document upload.

Military affiliation and application documents use the same file rules. The caller
chooses the S3 key. This module checks the names and signs the POST.
"""

from common_lambdas.exceptions import CCInvalidRequestException

ALLOWED_DOCUMENT_EXTENSIONS = ('pdf', 'jpg', 'jpeg', 'png', 'docx')
MAX_DOCUMENT_BYTES = 10 * 1024 * 1024
MIN_DOCUMENT_BYTES = 1
MAX_FILENAMES_PER_REQUEST = 10
MAX_FILENAME_LENGTH = 150
PRESIGNED_POST_EXPIRES_SECONDS = 600


def validate_document_filenames(file_names: list[str]) -> list[tuple[str, str]]:
    """Return ``(stem, extension)`` for each name.

    ``extension`` is lowercase. The stem is the original text before the last dot.
    """
    if not isinstance(file_names, list):
        raise CCInvalidRequestException('fileNames must be a list')
    if len(file_names) > MAX_FILENAMES_PER_REQUEST:
        raise CCInvalidRequestException(f'A request can include at most {MAX_FILENAMES_PER_REQUEST} file names')
    allowed = {extension.lower() for extension in ALLOWED_DOCUMENT_EXTENSIONS}
    parsed: list[tuple[str, str]] = []
    for file_name in file_names:
        if not isinstance(file_name, str):
            raise CCInvalidRequestException('File name must be a string')
        if len(file_name) > MAX_FILENAME_LENGTH:
            raise CCInvalidRequestException(f'File name must be {MAX_FILENAME_LENGTH} characters or fewer')
        if '/' in file_name or '\\' in file_name:
            raise CCInvalidRequestException('File name cannot contain a slash')
        stem, dot, extension = file_name.rpartition('.')
        if not dot or not stem or not extension:
            raise CCInvalidRequestException('File name must include an extension')
        if extension.lower() not in allowed:
            raise CCInvalidRequestException(
                f'Invalid file type "{extension}" The following file types '
                f'are supported: {ALLOWED_DOCUMENT_EXTENSIONS}'
            )
        parsed.append((stem, extension.lower()))
    return parsed


def document_presigned_posts(s3_client, *, bucket: str, keys: list[str]) -> list[dict]:
    """Return one presigned POST for each key, in order."""
    uploads = []
    for key in keys:
        uploads.append(
            s3_client.generate_presigned_post(
                Bucket=bucket,
                Key=key,
                Conditions=[['content-length-range', MIN_DOCUMENT_BYTES, MAX_DOCUMENT_BYTES]],
                ExpiresIn=PRESIGNED_POST_EXPIRES_SECONDS,
            )
        )
    return uploads
