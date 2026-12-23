import unittest
from unittest.mock import Mock

from cc_common.document_upload import (
    ALLOWED_DOCUMENT_EXTENSIONS,
    MAX_DOCUMENT_BYTES,
    MAX_FILENAMES_PER_REQUEST,
    MIN_DOCUMENT_BYTES,
    PRESIGNED_POST_EXPIRES_SECONDS,
    document_presigned_posts,
    validate_document_filenames,
)
from cc_common.exceptions import CCInvalidRequestException


class TestDocumentUpload(unittest.TestCase):
    def test_validate_accepts_one_extension_and_lowercases_it(self):
        self.assertEqual([('Notes', 'pdf')], validate_document_filenames(['Notes.PDF']))
        self.assertEqual(ALLOWED_DOCUMENT_EXTENSIONS, ('pdf', 'jpg', 'jpeg', 'png', 'docx'))

    def test_validate_rejects_an_unknown_extension(self):
        with self.assertRaises(CCInvalidRequestException) as raised:
            validate_document_filenames(['military_affiliation.guff'])
        self.assertIn('Invalid file type "guff"', raised.exception.message)
        self.assertIn(str(ALLOWED_DOCUMENT_EXTENSIONS), raised.exception.message)

    def test_validate_rejects_a_slash_and_too_many_names(self):
        with self.assertRaises(CCInvalidRequestException) as slash:
            validate_document_filenames(['folder/orders.pdf'])
        self.assertIn('slash', slash.exception.message)

        names = [f'file-{index}.pdf' for index in range(MAX_FILENAMES_PER_REQUEST + 1)]
        with self.assertRaises(CCInvalidRequestException) as too_many:
            validate_document_filenames(names)
        self.assertIn(str(MAX_FILENAMES_PER_REQUEST), too_many.exception.message)

    def test_presign_rejects_an_empty_object(self):
        client = Mock()
        client.generate_presigned_post.return_value = {'url': 'https://example.com', 'fields': {}}

        uploads = document_presigned_posts(client, bucket='provider-bucket', keys=['one', 'two'])

        self.assertEqual(2, len(uploads))
        self.assertEqual(2, client.generate_presigned_post.call_count)
        conditions = client.generate_presigned_post.call_args_list[0].kwargs['Conditions']
        self.assertEqual([['content-length-range', MIN_DOCUMENT_BYTES, MAX_DOCUMENT_BYTES]], conditions)
        self.assertEqual(1, MIN_DOCUMENT_BYTES)
        self.assertEqual(PRESIGNED_POST_EXPIRES_SECONDS, client.generate_presigned_post.call_args.kwargs['ExpiresIn'])
