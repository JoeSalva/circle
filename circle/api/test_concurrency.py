import threading
import unittest

from django.db import close_old_connections, connection
from django.test import TransactionTestCase
from rest_framework.test import APIClient
from rest_framework import status
from core.models import User, Post, Like, Saved, Following


@unittest.skipUnless(
    connection.vendor == 'postgresql',
    'Row locks need PostgreSQL. The CI workflow runs this suite on Postgres.',
)
class ToggleConcurrencyTestCase(TransactionTestCase):
    """Fire two identical toggle requests at the same time.

    The second request waits for the row lock of the first one. It must see
    the new state and undo the change, so no duplicate row can be created.
    """

    def setUp(self):
        self.user = User.objects.create_user(username='racer', password='test123')
        self.target = User.objects.create_user(username='target', password='test123')
        self.post = Post.objects.create(user=self.user, post='Race post')

    def send_together(self, url_builder):
        barrier = threading.Barrier(2)
        results = []
        errors = []
        lock = threading.Lock()

        def worker():
            close_old_connections()
            try:
                client = APIClient()
                client.force_authenticate(user=User.objects.get(pk=self.user.pk))
                barrier.wait(timeout=10)
                response = client.post(url_builder())
                with lock:
                    results.append((response.status_code, response.data))
            except Exception as exc:  # noqa: BLE001
                with lock:
                    errors.append(exc)
            finally:
                connection.close()

        threads = [threading.Thread(target=worker) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=30)
        self.assertFalse(errors, f'Thread errors: {errors}')
        self.assertEqual(len(results), 2)
        return results

    def test_simultaneous_like_toggles_leave_no_like(self):
        results = self.send_together(
            lambda: f'/posts/{self.post.post_id}/like'
        )
        codes = [code for code, _ in results]
        liked = sorted(data['liked'] for _, data in results)
        self.assertEqual(codes, [status.HTTP_200_OK, status.HTTP_200_OK])
        self.assertEqual(liked, [False, True])
        self.assertEqual(
            Like.objects.filter(user=self.user, post=self.post).count(), 0
        )

    def test_simultaneous_save_toggles_leave_no_save(self):
        results = self.send_together(
            lambda: f'/posts/{self.post.post_id}/save'
        )
        codes = [code for code, _ in results]
        saved = sorted(data['saved'] for _, data in results)
        self.assertEqual(codes, [status.HTTP_200_OK, status.HTTP_200_OK])
        self.assertEqual(saved, [False, True])
        self.assertEqual(
            Saved.objects.filter(user=self.user, post=self.post).count(), 0
        )

    def test_simultaneous_follow_toggles_leave_no_follow(self):
        results = self.send_together(
            lambda: f'/follow/user/{self.target.id}'
        )
        codes = [code for code, _ in results]
        following = sorted(data['following'] for _, data in results)
        self.assertEqual(codes, [status.HTTP_200_OK, status.HTTP_200_OK])
        self.assertEqual(following, [False, True])
        self.assertEqual(
            Following.objects.filter(
                follower=self.user, following=self.target
            ).count(),
            0,
        )
