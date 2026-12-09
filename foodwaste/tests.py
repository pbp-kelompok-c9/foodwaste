"""Test penyajian dan penyimpanan foto unggahan (media) di tingkat proyek."""

import importlib
import os
import shutil
import tempfile
from unittest import mock

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, override_settings
from django.urls import clear_url_caches

import foodwaste.urls


class MediaServingTests(SimpleTestCase):
    """Di PWS (DEBUG=False) /media/ tetap disajikan bila Cloudinary belum diatur."""

    def setUp(self):
        self.media_root = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.media_root, 'reports'))
        with open(os.path.join(self.media_root, 'reports', 'foto.jpg'), 'wb') as f:
            f.write(b'isi-foto')
        self.addCleanup(shutil.rmtree, self.media_root)
        self.addCleanup(self._reload_urls)

    def _reload_urls(self):
        importlib.reload(foodwaste.urls)
        clear_url_caches()

    def _get(self, **settings):
        with override_settings(MEDIA_ROOT=self.media_root, **settings):
            self._reload_urls()
            return self.client.get('/media/reports/foto.jpg')

    def test_media_served_in_production_without_cloudinary(self):
        response = self._get(DEBUG=False, USE_CLOUDINARY=False)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(b''.join(response.streaming_content), b'isi-foto')

    def test_media_route_not_added_when_cloudinary_is_used(self):
        response = self._get(DEBUG=False, USE_CLOUDINARY=True)
        self.assertEqual(response.status_code, 404)

    def test_media_served_locally_in_debug(self):
        self.assertEqual(self._get(DEBUG=True, USE_CLOUDINARY=False).status_code, 200)


@mock.patch.dict(os.environ, {'CLOUDINARY_URL': 'cloudinary://123456:rahasia-palsu@demo'})
class CloudinaryStorageTests(SimpleTestCase):
    """Penyimpanan Cloudinary memakai kredensial dari CLOUDINARY_URL (tanpa akses jaringan)."""

    def _storage(self):
        # Baca ulang CLOUDINARY_URL palsu, lalu jalankan pengaturan paket (termasuk
        # secure=True) seperti saat aplikasi mulai.
        import cloudinary
        import cloudinary_storage.app_settings
        cloudinary.reset_config()
        importlib.reload(cloudinary_storage.app_settings)
        from cloudinary_storage.storage import MediaCloudinaryStorage
        return MediaCloudinaryStorage()

    def test_url_points_to_cloudinary_over_https(self):
        url = self._storage().url('media/reports/2026/12/foto')
        self.assertTrue(url.startswith('https://res.cloudinary.com/demo/image/upload/'), url)
        self.assertTrue(url.endswith('/media/reports/2026/12/foto'), url)

    def test_save_uploads_to_folder_and_returns_public_id(self):
        storage = self._storage()
        upload = SimpleUploadedFile('foto.jpg', b'isi-foto', content_type='image/jpeg')
        with mock.patch('cloudinary.uploader.upload',
                        return_value={'public_id': 'media/reports/2026/12/foto_abc'}) as uploaded, \
                mock.patch.object(storage, 'exists', return_value=False):
            name = storage.save('reports/2026/12/foto.jpg', upload)
        self.assertEqual(name, 'media/reports/2026/12/foto_abc')
        self.assertEqual(uploaded.call_args.kwargs['folder'], 'media/reports/2026/12')
