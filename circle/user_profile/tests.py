from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework import status
from core.models import User, Post, Following
from .models import Profile


class ProfileAPITestCase(TestCase):
    """Test cases for Profile API endpoints."""
    
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(username='testuser', password='test123')
        self.user2 = User.objects.create_user(username='testuser2', password='test123')
        self.client.force_authenticate(user=self.user)

    def test_list_profiles_excludes_current_user(self):
        """Test listing profiles excludes current user."""
        response = self.client.get('/users/profile/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        usernames = [p.get('username') for p in response.data.get('results', [])] # type: ignore
        self.assertNotIn('testuser', usernames)
        self.assertIn('testuser2', usernames)

    def test_retrieve_user_profile(self):
        """Test retrieving a specific user's profile."""
        response = self.client.get(f'/user/{self.user2.id}/profile/') # type: ignore
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['username'], 'testuser2') # type: ignore

    def test_retrieve_profile_flags_when_not_following(self):
        """Test follow flags are false when there is no follow in either direction."""
        response = self.client.get(f'/user/{self.user2.id}/profile/') # type: ignore
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(response.data['user_follows']) # type: ignore
        self.assertFalse(response.data['follows_user']) # type: ignore

    def test_retrieve_profile_flags_when_current_user_follows(self):
        """Test user_follows is true when the current user follows the profile user."""
        Following.objects.create(follower=self.user, following=self.user2)
        response = self.client.get(f'/user/{self.user2.id}/profile/') # type: ignore
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data['user_follows']) # type: ignore
        self.assertFalse(response.data['follows_user']) # type: ignore

    def test_retrieve_profile_flags_when_profile_user_follows(self):
        """Test follows_user is true when the profile user follows the current user."""
        Following.objects.create(follower=self.user2, following=self.user)
        response = self.client.get(f'/user/{self.user2.id}/profile/') # type: ignore
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(response.data['user_follows']) # type: ignore
        self.assertTrue(response.data['follows_user']) # type: ignore

    def test_retrieve_profile_flags_when_both_follow(self):
        """Test both follow flags are true when both users follow each other."""
        Following.objects.create(follower=self.user, following=self.user2)
        Following.objects.create(follower=self.user2, following=self.user)
        response = self.client.get(f'/user/{self.user2.id}/profile/') # type: ignore
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data['user_follows']) # type: ignore
        self.assertTrue(response.data['follows_user']) # type: ignore

    def test_retrieve_logged_user_profile(self):
        """Test retrieving current user's profile."""
        response = self.client.get('/user/me/profile/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_update_logged_user_profile(self):
        """Test updating current user's profile."""
        data = {'desc': 'Updated bio', 'location': 'NYC'}
        response = self.client.patch('/user/me/profile/', data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)


class UserPostsAPITestCase(TestCase):
    """Test cases for User Posts API endpoints."""
    
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(username='testuser', password='test123')
        self.user2 = User.objects.create_user(username='testuser2', password='test123')
        self.client.force_authenticate(user=self.user)
        self.post = Post.objects.create(user=self.user, post='My post')

    def test_list_own_posts(self):
        """Test listing current user's posts."""
        response = self.client.get('/user/me/posts/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_create_post_from_profile(self):
        """Test creating post from user posts endpoint."""
        data = {'post': 'New post via profile'}
        response = self.client.post('/user/me/posts/', data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    def test_list_other_user_posts(self):
        """Test listing another user's posts."""
        response = self.client.get(f'/user/{self.user2.id}/posts/') # type: ignore
        self.assertEqual(response.status_code, status.HTTP_200_OK)
