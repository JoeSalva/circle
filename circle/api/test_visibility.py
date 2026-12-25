from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework import status
from core.models import User, Post, Like, Saved, Comment, Following


class VisibilityTestBase(TestCase):
    """Shared setup for post visibility tests."""

    def setUp(self):
        self.client = APIClient()
        self.owner = User.objects.create_user(username='owner', password='test123')
        self.follower = User.objects.create_user(username='follower', password='test123')
        self.stranger = User.objects.create_user(username='stranger', password='test123')
        Following.objects.create(follower=self.follower, following=self.owner)
        self.public_post = Post.objects.create(
            user=self.owner, post='Public post', visibility='public'
        )
        self.private_post = Post.objects.create(
            user=self.owner, post='Private post', visibility='private'
        )

    def as_user(self, user):
        self.client.force_authenticate(user=user)

    def result_ids(self, response):
        data = response.data
        results = data['results'] if isinstance(data, dict) and 'results' in data else data
        return {str(item['post_id']) for item in results}


class VisibleToQuerysetTestCase(VisibilityTestBase):
    """Test Post.objects.visible_to directly."""

    def test_anonymous_sees_public_only(self):
        self.assertEqual(
            set(Post.objects.visible_to(None)), {self.public_post}
        )

    def test_stranger_sees_public_only(self):
        self.assertEqual(
            set(Post.objects.visible_to(self.stranger)), {self.public_post}
        )

    def test_follower_sees_public_and_private(self):
        self.assertEqual(
            set(Post.objects.visible_to(self.follower)),
            {self.public_post, self.private_post},
        )

    def test_owner_sees_own_private_post(self):
        self.assertEqual(
            set(Post.objects.visible_to(self.owner)),
            {self.public_post, self.private_post},
        )


class FeedVisibilityTestCase(VisibilityTestBase):
    """Test the main feed /posts/."""

    def test_anonymous_feed(self):
        self.as_user(None)
        response = self.client.get('/posts/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(self.result_ids(response), {str(self.public_post.post_id)})

    def test_stranger_feed(self):
        self.as_user(self.stranger)
        response = self.client.get('/posts/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(self.result_ids(response), {str(self.public_post.post_id)})

    def test_follower_feed(self):
        self.as_user(self.follower)
        response = self.client.get('/posts/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            self.result_ids(response),
            {str(self.public_post.post_id), str(self.private_post.post_id)},
        )

    def test_owner_feed(self):
        self.as_user(self.owner)
        response = self.client.get('/posts/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            self.result_ids(response),
            {str(self.public_post.post_id), str(self.private_post.post_id)},
        )


class DetailVisibilityTestCase(VisibilityTestBase):
    """Test post detail /posts/<id>."""

    def test_anonymous_public_ok_private_404(self):
        self.as_user(None)
        self.assertEqual(
            self.client.get(f'/posts/{self.public_post.post_id}').status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.get(f'/posts/{self.private_post.post_id}').status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_stranger_public_ok_private_404(self):
        self.as_user(self.stranger)
        self.assertEqual(
            self.client.get(f'/posts/{self.public_post.post_id}').status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.get(f'/posts/{self.private_post.post_id}').status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_follower_can_view_private(self):
        self.as_user(self.follower)
        response = self.client.get(f'/posts/{self.private_post.post_id}')
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_owner_can_view_own_private(self):
        self.as_user(self.owner)
        response = self.client.get(f'/posts/{self.private_post.post_id}')
        self.assertEqual(response.status_code, status.HTTP_200_OK)


class UserPostsVisibilityTestCase(VisibilityTestBase):
    """Test user posts list /user/<id>/posts/."""

    def test_stranger_sees_public_only(self):
        self.as_user(self.stranger)
        response = self.client.get(f'/user/{self.owner.id}/posts/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(self.result_ids(response), {str(self.public_post.post_id)})

    def test_follower_sees_all(self):
        self.as_user(self.follower)
        response = self.client.get(f'/user/{self.owner.id}/posts/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            self.result_ids(response),
            {str(self.public_post.post_id), str(self.private_post.post_id)},
        )

    def test_owner_sees_all(self):
        self.as_user(self.owner)
        response = self.client.get(f'/user/{self.owner.id}/posts/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            self.result_ids(response),
            {str(self.public_post.post_id), str(self.private_post.post_id)},
        )


class FollowingFeedVisibilityTestCase(VisibilityTestBase):
    """Test the following feed /following/posts/."""

    def test_follower_sees_private_post_of_followed_user(self):
        self.as_user(self.follower)
        response = self.client.get('/following/posts/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            self.result_ids(response),
            {str(self.public_post.post_id), str(self.private_post.post_id)},
        )

    def test_stranger_sees_no_posts(self):
        self.as_user(self.stranger)
        response = self.client.get('/following/posts/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(self.result_ids(response), set())


class InteractionVisibilityTestCase(VisibilityTestBase):
    """Test like, save and comment endpoints on private posts."""

    def test_stranger_cannot_like_private_post(self):
        self.as_user(self.stranger)
        response = self.client.post(f'/posts/{self.private_post.post_id}/like')
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertFalse(
            Like.objects.filter(user=self.stranger, post=self.private_post).exists()
        )

    def test_follower_can_like_private_post(self):
        self.as_user(self.follower)
        response = self.client.post(f'/posts/{self.private_post.post_id}/like')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(
            Like.objects.filter(user=self.follower, post=self.private_post).exists()
        )

    def test_stranger_cannot_save_private_post(self):
        self.as_user(self.stranger)
        response = self.client.post(f'/posts/{self.private_post.post_id}/save')
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertFalse(
            Saved.objects.filter(user=self.stranger, post=self.private_post).exists()
        )

    def test_follower_can_save_private_post(self):
        self.as_user(self.follower)
        response = self.client.post(f'/posts/{self.private_post.post_id}/save')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(
            Saved.objects.filter(user=self.follower, post=self.private_post).exists()
        )

    def test_stranger_cannot_list_comments_on_private_post(self):
        Comment.objects.create(user=self.owner, post=self.private_post, comment='Hidden')
        self.as_user(self.stranger)
        response = self.client.get(f'/posts/{self.private_post.post_id}/comments')
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_follower_can_list_comments_on_private_post(self):
        Comment.objects.create(user=self.owner, post=self.private_post, comment='Hidden')
        self.as_user(self.follower)
        response = self.client.get(f'/posts/{self.private_post.post_id}/comments')
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_stranger_cannot_comment_on_private_post(self):
        self.as_user(self.stranger)
        response = self.client.post(
            f'/posts/{self.private_post.post_id}/comments',
            {'comment': 'Intrusion'},
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertFalse(
            Comment.objects.filter(user=self.stranger, post=self.private_post).exists()
        )

    def test_follower_can_comment_on_private_post(self):
        self.as_user(self.follower)
        response = self.client.post(
            f'/posts/{self.private_post.post_id}/comments',
            {'comment': 'Nice'},
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(
            Comment.objects.filter(user=self.follower, post=self.private_post).exists()
        )

    def test_owner_still_sees_own_posts_in_own_list(self):
        self.as_user(self.owner)
        response = self.client.get('/user/me/posts/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            self.result_ids(response),
            {str(self.public_post.post_id), str(self.private_post.post_id)},
        )


class ProfileCountVisibilityTestCase(VisibilityTestBase):
    """Test that profile total_posts counts only visible posts."""

    def list_results(self, response):
        data = response.data
        return data['results'] if isinstance(data, dict) and 'results' in data else data

    def owner_total_posts_in_list(self, response):
        for item in self.list_results(response):
            if item['username'] == 'owner':
                return item['total_posts']
        self.fail('Owner profile not in list')

    def test_profile_list_counts_for_follower_and_stranger(self):
        self.as_user(self.follower)
        response = self.client.get('/users/profile/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(self.owner_total_posts_in_list(response), 2)

        self.as_user(self.stranger)
        response = self.client.get('/users/profile/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(self.owner_total_posts_in_list(response), 1)

    def test_user_profile_counts_for_owner_follower_stranger(self):
        self.as_user(self.owner)
        response = self.client.get(f'/user/{self.owner.id}/profile/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['total_posts'], 2)

        self.as_user(self.follower)
        response = self.client.get(f'/user/{self.owner.id}/profile/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['total_posts'], 2)

        self.as_user(self.stranger)
        response = self.client.get(f'/user/{self.owner.id}/profile/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['total_posts'], 1)

    def test_own_profile_counts_private_posts_for_owner(self):
        self.as_user(self.owner)
        response = self.client.get('/user/me/profile/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['total_posts'], 2)


class LikedSavedVisibilityTestCase(VisibilityTestBase):
    """Test that liked and saved lists hide posts the user can no longer see."""

    def setUp(self):
        super().setUp()
        Like.objects.create(user=self.follower, post=self.private_post)
        Saved.objects.create(user=self.follower, post=self.private_post)

    def test_follower_sees_private_post_in_liked_and_saved_lists(self):
        self.as_user(self.follower)
        liked = self.client.get('/liked/posts/')
        saved = self.client.get('/saved/posts/')
        self.assertEqual(self.result_ids(liked), {str(self.private_post.post_id)})
        self.assertEqual(self.result_ids(saved), {str(self.private_post.post_id)})

    def test_unfollowed_user_no_longer_sees_private_post_in_lists(self):
        Following.objects.filter(
            follower=self.follower, following=self.owner
        ).delete()
        self.as_user(self.follower)
        liked = self.client.get('/liked/posts/')
        saved = self.client.get('/saved/posts/')
        self.assertEqual(self.result_ids(liked), set())
        self.assertEqual(self.result_ids(saved), set())
