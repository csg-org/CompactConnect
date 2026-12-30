"""Tests for staging shared lambda overlays and copying the local common-lambdas wheel."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from common_constructs.common_lambdas_sync import (
    copy_local_common_lambdas_wheel,
    stage_shared_lambda_overlay,
)


class TestCopyLocalCommonLambdasWheel(TestCase):
    def test_copies_wheel_into_entry(self):
        with TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            dist = tmp_path / 'dist'
            dist.mkdir()
            source = dist / 'common_lambdas-0.1.0-py3-none-any.whl'
            source.write_bytes(b'wheel')
            entry = tmp_path / 'common'
            entry.mkdir()
            (entry / 'requirements.txt').write_text('common-lambdas==0.1.0\n', encoding='utf-8')

            with patch('common_constructs.common_lambdas_sync._wheel_source', return_value=source):
                dest = copy_local_common_lambdas_wheel(entry)

            self.assertEqual(dest, entry / 'common_lambdas-0.1.0-py3-none-any.whl')
            self.assertEqual(dest.read_bytes(), b'wheel')

    def test_skips_missing_entry_directory(self):
        with TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            result = copy_local_common_lambdas_wheel(tmp_path / 'missing')
            self.assertIsNone(result)

    def test_skips_fixture_directories(self):
        with TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            fixtures_entry = tmp_path / 'fixtures' / 'lambdas' / 'python' / 'common'
            fixtures_entry.mkdir(parents=True)
            (fixtures_entry / 'requirements.txt').write_text('common-lambdas==0.1.0\n', encoding='utf-8')
            result = copy_local_common_lambdas_wheel(fixtures_entry)
            self.assertIsNone(result)

    def test_skips_layer_entries_that_do_not_pin_common_lambdas(self):
        with TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            dist = tmp_path / 'dist'
            dist.mkdir()
            source = dist / 'common_lambdas-0.1.0-py3-none-any.whl'
            source.write_bytes(b'wheel')
            entry = tmp_path / 'common'
            entry.mkdir()
            (entry / 'requirements.txt').write_text('boto3==1.43.46\n', encoding='utf-8')

            with patch('common_constructs.common_lambdas_sync._wheel_source', return_value=source):
                result = copy_local_common_lambdas_wheel(entry)

            self.assertIsNone(result)
            self.assertFalse((entry / 'common_lambdas-0.1.0-py3-none-any.whl').exists())


class TestStageSharedLambdaOverlay(TestCase):
    def test_overlays_app_files_on_installed_lambdas(self):
        with TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            shared = tmp_path / 'installed' / 'search'
            shared.mkdir(parents=True)
            (shared / 'opensearch_client.py').write_text('SHARED = 1\n', encoding='utf-8')
            (shared / 'handlers').mkdir()
            (shared / 'handlers' / 'search.py').write_text('SHARED_HANDLER = 1\n', encoding='utf-8')

            app_root = tmp_path / 'app'
            app_dir = app_root / 'lambdas' / 'python' / 'search'
            app_dir.mkdir(parents=True)
            (app_dir / 'search_api_handler.py').write_text('APP = 1\n', encoding='utf-8')

            cwd = Path.cwd()
            try:
                os.chdir(app_root)
                with patch(
                    'common_constructs.common_lambdas_sync.installed_lambdas_dir',
                    return_value=tmp_path / 'installed',
                ):
                    dest = Path(stage_shared_lambda_overlay('search'))
                self.assertTrue((dest / 'opensearch_client.py').is_file())
                self.assertTrue((dest / 'handlers' / 'search.py').is_file())
                self.assertEqual((dest / 'search_api_handler.py').read_text(encoding='utf-8'), 'APP = 1\n')
            finally:
                os.chdir(cwd)
