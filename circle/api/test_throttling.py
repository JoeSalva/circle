from unittest.mock import patch

from django.conf import settings
from django.core.cache import cache
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework.throttling import ScopedRateThrottle

from core.models import Post, User

PASSWORD = 'Str0ngPass!234'


class ThrottleTestCase(TestCase):
    """Use the real throttle rates; settings sets them to None during tests."""

    def setUp(self):
        cache.clear()
        throttle_patch = patch.object(
            ScopedRateThrottle, 'THROTTLE_RATES', settings.THROTTLE_RATES
        )
        throttle_patch.start()
        self.addCleanup(throttle_patch.stop)
        self.addCleanup(cache.clear)
        self.client = APIClient()


class LoginThrottleTestCase(ThrottleTestCase):
    def test_login_returns_429_at_limit(self):
        User.objects.create_user(username='loginuser', password=PASSWORD)
        data = {'username': 'loginuser', 'password': PASSWORD}

        for _ in range(5):
            response = self.client.post('/api/token/', data)
            self.assertEqual(response.status_code, status.HTTP_200_OK)

        response = self.client.post('/api/token/', data)
        self.assertEqual(response.status_code, status.HTTP_429_TOO_MANY_REQUESTS)


class SignUpThrottleTestCase(ThrottleTestCase):
    def test_signup_returns_429_at_limit(self):
        for i in range(5):
            response = self.client.post('/auth/signup/', {
                'username': f'signupuser{i}',
                'password': PASSWORD,
            })
            self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        response = self.client.post('/auth/signup/', {
            'username': 'signupuser5',
            'password': PASSWORD,
        })
        self.assertEqual(response.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertFalse(User.objects.filter(username='signupuser5').exists())


class AnonymousReadThrottleTestCase(ThrottleTestCase):
    def setUp(self):
        super().setUp()
        owner = User.objects.create_user(username='owner', password=PASSWORD)
        self.post = Post.objects.create(user=owner, post='public post', visibility='public')

    def test_anonymous_post_list_returns_429_at_limit(self):
        for _ in range(2):
            response = self.client.get('/posts/')
            self.assertEqual(response.status_code, status.HTTP_200_OK)

        response = self.client.get('/posts/')
        self.assertEqual(response.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_anonymous_post_detail_returns_429_at_limit(self):
        url = f'/posts/{self.post.post_id}'
        for _ in range(2):
            response = self.client.get(url)
            self.assertEqual(response.status_code, status.HTTP_200_OK)

        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_429_TOO_MANY_REQUESTS)


class AuthNotBlockedByAnonymousLimitTestCase(ThrottleTestCase):
    def test_auth_endpoints_work_after_anonymous_read_limit_is_hit(self):
        for _ in range(2):
            response = self.client.get('/posts/')
            self.assertEqual(response.status_code, status.HTTP_200_OK)

        response = self.client.get('/posts/')
        self.assertEqual(response.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

        response = self.client.post('/auth/signup/', {
            'username': 'newuser',
            'password': PASSWORD,
        })
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        response = self.client.post('/api/token/', {
            'username': 'newuser',
            'password': PASSWORD,
        })
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        response = self.client.post('/api/token/refresh/', {
            'refresh': response.data['refresh'],  # type: ignore
        })
        self.assertEqual(response.status_code, status.HTTP_200_OK)


class AuthThrottleTestCase(ThrottleTestCase):
    def test_logout_returns_429_at_auth_limit(self):
        user = User.objects.create_user(username='authuser', password=PASSWORD)
        self.client.force_authenticate(user=user)

        for _ in range(10):
            response = self.client.post('/auth/logout/', {'refresh': 'bad'})
            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        response = self.client.post('/auth/logout/', {'refresh': 'bad'})
        self.assertEqual(response.status_code, status.HTTP_429_TOO_MANY_REQUESTS)


class WriteThrottleTestCase(ThrottleTestCase):
    def setUp(self):
        super().setUp()
        self.user = User.objects.create_user(username='writer', password=PASSWORD)
        self.other = User.objects.create_user(username='target', password=PASSWORD)
        self.post = Post.objects.create(user=self.other, post='public post', visibility='public')
        self.client.force_authenticate(user=self.user)

    def test_write_actions_return_429_at_limit(self):
        like_url = f'/posts/{self.post.post_id}/like'
        for _ in range(20):
            response = self.client.post(like_url)
            self.assertEqual(response.status_code, status.HTTP_200_OK)

        write_requests = [
            like_url,
            f'/posts/{self.post.post_id}/save',
            f'/follow/user/{self.other.id}',
            f'/posts/{self.post.post_id}/comments',
        ]
        for url in write_requests:
            response = self.client.post(url, {'comment': 'nice'}, format='json')
            self.assertEqual(response.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_writes_do_not_use_read_scope(self):
        for _ in range(21):
            self.client.post(f'/posts/{self.post.post_id}/like')

        response = self.client.get('/posts/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        response = self.client.get(f'/posts/{self.post.post_id}/comments')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
