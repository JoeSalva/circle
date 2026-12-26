from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework import status
from core.models import User, Post, Like, Comment, Following, Saved


def result_items(response):
    data = response.data
    return data['results'] if isinstance(data, dict) and 'results' in data else data


class FeedTestCase(TestCase):
    """Test the main feed: order, pagination, filters, and following feed."""

    def setUp(self):
        self.client = APIClient()
        self.viewer = User.objects.create_user(username='viewer', password='test123')
        self.author = User.objects.create_user(username='author', password='test123')
        self.client.force_authenticate(user=self.viewer)

    def test_feed_is_newest_first(self):
        older = Post.objects.create(user=self.author, post='Older post')
        newer = Post.objects.create(user=self.author, post='Newer post')
        response = self.client.get('/posts/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        ids = [item['post_id'] for item in result_items(response)]
        self.assertEqual(ids, [str(newer.post_id), str(older.post_id)])

    def test_feed_pagination(self):
        for i in range(12):
            Post.objects.create(user=self.author, post=f'Post {i}')
        first = self.client.get('/posts/')
        self.assertEqual(first.status_code, status.HTTP_200_OK)
        self.assertEqual(len(result_items(first)), 10)
        self.assertIsNotNone(first.data['next'])

        second = self.client.get('/posts/?page=2')
        self.assertEqual(second.status_code, status.HTTP_200_OK)
        self.assertEqual(len(result_items(second)), 2)

        empty = self.client.get('/posts/?page=3')
        self.assertEqual(empty.status_code, status.HTTP_404_NOT_FOUND)

    def test_feed_filter_by_username_and_text_search(self):
        Post.objects.create(user=self.author, post='Django tips')
        Post.objects.create(user=self.viewer, post='Django question')
        Post.objects.create(user=self.author, post='Cooking recipe')

        by_username = self.client.get('/posts/?username=author')
        self.assertEqual(by_username.status_code, status.HTTP_200_OK)
        self.assertEqual(len(result_items(by_username)), 2)

        by_search = self.client.get('/posts/?search=Django')
        self.assertEqual(by_search.status_code, status.HTTP_200_OK)
        self.assertEqual(len(result_items(by_search)), 2)

        by_text = self.client.get('/posts/?post__icontains=recipe')
        self.assertEqual(by_text.status_code, status.HTTP_200_OK)
        self.assertEqual(len(result_items(by_text)), 1)

    def test_following_feed_shows_only_followed_users(self):
        followed = User.objects.create_user(username='followed', password='test123')
        Following.objects.create(follower=self.viewer, following=followed)
        kept = Post.objects.create(user=followed, post='From followed user')
        Post.objects.create(user=self.author, post='From stranger')
        response = self.client.get('/following/posts/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        ids = [item['post_id'] for item in result_items(response)]
        self.assertEqual(ids, [str(kept.post_id)])


class PostFlagTestCase(TestCase):
    """Test is_liked and is_saved flags on post endpoints."""

    def setUp(self):
        self.client = APIClient()
        self.owner = User.objects.create_user(username='owner', password='test123')
        self.viewer = User.objects.create_user(username='viewer', password='test123')
        self.other = User.objects.create_user(username='other', password='test123')
        self.post = Post.objects.create(user=self.owner, post='Flag post')
        Like.objects.create(user=self.viewer, post=self.post)
        Like.objects.create(user=self.other, post=self.post)
        Saved.objects.create(user=self.viewer, post=self.post)

    def get_item(self, response, post_id):
        for item in result_items(response):
            if str(item['post_id']) == str(post_id):
                return item
        self.fail('Post not found in response')

    def test_feed_flags_for_authenticated_user(self):
        self.client.force_authenticate(user=self.viewer)
        response = self.client.get('/posts/')
        item = self.get_item(response, self.post.post_id)
        self.assertTrue(item['is_liked'])
        self.assertTrue(item['is_saved'])

    def test_feed_flags_are_false_for_other_user(self):
        self.client.force_authenticate(user=self.other)
        response = self.client.get('/posts/')
        item = self.get_item(response, self.post.post_id)
        self.assertTrue(item['is_liked'])
        self.assertFalse(item['is_saved'])

    def test_feed_flags_are_false_for_anonymous_user(self):
        self.client.force_authenticate(user=None)
        response = self.client.get('/posts/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        item = self.get_item(response, self.post.post_id)
        self.assertFalse(item['is_liked'])
        self.assertFalse(item['is_saved'])

    def test_detail_flags_for_authenticated_user(self):
        self.client.force_authenticate(user=self.viewer)
        response = self.client.get(f'/posts/{self.post.post_id}')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data['is_liked'])
        self.assertTrue(response.data['is_saved'])

    def test_detail_flags_for_anonymous_user(self):
        self.client.force_authenticate(user=None)
        response = self.client.get(f'/posts/{self.post.post_id}')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(response.data['is_liked'])
        self.assertFalse(response.data['is_saved'])

    def test_liked_and_saved_lists_set_flags(self):
        self.client.force_authenticate(user=self.viewer)
        liked = self.get_item(self.client.get('/liked/posts/'), self.post.post_id)
        saved = self.get_item(self.client.get('/saved/posts/'), self.post.post_id)
        self.assertTrue(liked['is_liked'])
        self.assertTrue(liked['is_saved'])
        self.assertTrue(saved['is_saved'])

    def test_user_posts_list_sets_is_liked(self):
        self.client.force_authenticate(user=self.viewer)
        response = self.client.get(f'/user/{self.owner.id}/posts/')
        item = self.get_item(response, self.post.post_id)
        self.assertTrue(item['is_liked'])
        self.assertNotIn('is_saved', item)


class PostCountTestCase(TestCase):
    """Test total_likes, total_comments, and total_saves annotations."""

    def setUp(self):
        self.client = APIClient()
        self.owner = User.objects.create_user(username='owner', password='test123')
        self.viewer = User.objects.create_user(username='viewer', password='test123')
        self.other = User.objects.create_user(username='other', password='test123')
        self.post = Post.objects.create(user=self.owner, post='Counted post')
        Like.objects.create(user=self.viewer, post=self.post)
        Like.objects.create(user=self.other, post=self.post)
        Comment.objects.create(user=self.viewer, post=self.post, comment='One')
        Comment.objects.create(user=self.other, post=self.post, comment='Two')
        Comment.objects.create(user=self.owner, post=self.post, comment='Three')
        Saved.objects.create(user=self.viewer, post=self.post)
        Saved.objects.create(user=self.other, post=self.post)

    def get_item(self, response):
        return result_items(response)[0]

    def test_feed_counts(self):
        self.client.force_authenticate(user=self.viewer)
        item = self.get_item(self.client.get('/posts/'))
        self.assertEqual(item['total_likes'], 2)
        self.assertEqual(item['total_comments'], 3)

    def test_detail_counts(self):
        self.client.force_authenticate(user=self.viewer)
        response = self.client.get(f'/posts/{self.post.post_id}')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['total_likes'], 2)
        self.assertEqual(response.data['total_comments'], 3)
        self.assertEqual(response.data['total_saves'], 2)

    def test_following_feed_counts(self):
        Following.objects.create(follower=self.viewer, following=self.owner)
        self.client.force_authenticate(user=self.viewer)
        item = self.get_item(self.client.get('/following/posts/'))
        self.assertEqual(item['total_likes'], 2)
        self.assertEqual(item['total_comments'], 3)

    def test_user_posts_counts(self):
        self.client.force_authenticate(user=self.viewer)
        item = self.get_item(self.client.get(f'/user/{self.owner.id}/posts/'))
        self.assertEqual(item['total_likes'], 2)
        self.assertEqual(item['total_comments'], 3)


class ProfileCountTestCase(TestCase):
    """Test followers and following counts on profile endpoints."""

    def setUp(self):
        self.client = APIClient()
        self.viewer = User.objects.create_user(username='viewer', password='test123')
        self.target = User.objects.create_user(username='target', password='test123')
        self.a = User.objects.create_user(username='a', password='test123')
        self.b = User.objects.create_user(username='b', password='test123')
        self.c = User.objects.create_user(username='c', password='test123')
        # target follows viewer and a; b, c follow target.
        Following.objects.create(follower=self.target, following=self.viewer)
        Following.objects.create(follower=self.target, following=self.a)
        Following.objects.create(follower=self.b, following=self.target)
        Following.objects.create(follower=self.c, following=self.target)
        self.client.force_authenticate(user=self.viewer)

    def test_profile_list_counts(self):
        response = self.client.get('/users/profile/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        by_name = {item['username']: item for item in result_items(response)}
        self.assertEqual(by_name['target']['followers'], 2)
        self.assertEqual(by_name['target']['following'], 2)

    def test_single_profile_counts(self):
        response = self.client.get(f'/user/{self.target.id}/profile/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['followers'], 2)
        self.assertEqual(response.data['following'], 2)

    def test_own_profile_counts(self):
        response = self.client.get('/user/me/profile/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['followers'], 1)
        self.assertEqual(response.data['following'], 0)
