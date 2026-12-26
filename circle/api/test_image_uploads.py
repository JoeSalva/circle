import os
import shutil
import tempfile
from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from PIL import Image
from rest_framework import status
from rest_framework.test import APIClient

from core.models import Post, User


def make_image_bytes(fmt='PNG', size=(10, 10), noise=False):
    """Build an image file in memory for upload tests."""
    if noise:
        raw = os.urandom(size[0] * size[1] * 3)
        image = Image.frombytes('RGB', size, raw)
    else:
        image = Image.new('RGB', size, color='red')
    buffer = BytesIO()
    image.save(buffer, format=fmt)
    return buffer.getvalue()


class ImageUploadValidationTestCase(TestCase):
    """Test size and type checks for post and comment images."""

    def setUp(self):
        self.media_dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.media_dir, ignore_errors=True)
        settings_override = override_settings(MEDIA_ROOT=self.media_dir)
        settings_override.enable()
        self.addCleanup(settings_override.disable)

        self.client = APIClient()
        self.user = User.objects.create_user(username='testuser', password='test123')
        self.client.force_authenticate(user=self.user)
        self.post = Post.objects.create(user=self.user, post='Test post')

    def upload_post_image(self, name, content):
        upload = SimpleUploadedFile(name, content, content_type='image/png')
        return self.client.post(
            '/posts/',
            {'post': 'Post with image', 'image': upload},
            format='multipart',
        )

    def upload_comment_image(self, name, content):
        upload = SimpleUploadedFile(name, content, content_type='image/png')
        return self.client.post(
            f'/posts/{self.post.post_id}/comments',
            {'comment': 'Comment with image', 'image': upload},
            format='multipart',
        )

    def test_post_accepts_png_image(self):
        response = self.upload_post_image('good.png', make_image_bytes('PNG'))
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    def test_comment_accepts_jpeg_image(self):
        response = self.upload_comment_image('good.jpg', make_image_bytes('JPEG'))
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    def test_post_rejects_large_image(self):
        big_image = make_image_bytes('PNG', size=(1400, 1400), noise=True)
        self.assertGreater(len(big_image), 5 * 1024 * 1024)
        response = self.upload_post_image('big.png', big_image)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('image', response.data) # type: ignore

    def test_comment_rejects_large_image(self):
        big_image = make_image_bytes('PNG', size=(1400, 1400), noise=True)
        response = self.upload_comment_image('big.png', big_image)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('image', response.data) # type: ignore

    def test_post_rejects_unsupported_image_type(self):
        response = self.upload_post_image('picture.bmp', make_image_bytes('BMP'))
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('image', response.data) # type: ignore

    def test_comment_rejects_unsupported_image_type(self):
        response = self.upload_comment_image('picture.bmp', make_image_bytes('BMP'))
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('image', response.data) # type: ignore

    def test_post_rejects_fake_image(self):
        response = self.upload_post_image('fake.png', b'this is not an image')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('image', response.data) # type: ignore

    def test_comment_rejects_fake_image(self):
        response = self.upload_comment_image('fake.png', b'this is not an image')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('image', response.data) # type: ignore
