from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework import status
from core.models import User


class SignUpAPITestCase(TestCase):
    """Test cases for Sign Up API endpoint."""
    
    def setUp(self):
        self.client = APIClient()

    def test_signup_success(self):
        """Test successful user signup."""
        data = {
            'username': 'newuser',
            'password': 'SecurePass123!'
        }
        response = self.client.post('/auth/signup/', data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(User.objects.filter(username='newuser').exists())

    def test_signup_weak_password(self):
        """Test signup with weak password."""
        data = {
            'username': 'newuser',
            'password': '123'  # Too short
        }
        response = self.client.post('/auth/signup/', data)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_signup_duplicate_username(self):
        """Test signup with existing username."""
        User.objects.create_user(username='existing', password='test123')
        data = {
            'username': 'existing',
            'password': 'SecurePass123!'
        }
        response = self.client.post('/auth/signup/', data)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class TokenAPITestCase(TestCase):
    """Test cases for JWT Token API endpoints."""
    
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(username='testuser', password='test123')

    def test_obtain_token(self):
        """Test obtaining JWT token."""
        data = {
            'username': 'testuser',
            'password': 'test123'
        }
        response = self.client.post('/api/token/', data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('access', response.data) # type: ignore
        self.assertIn('refresh', response.data) # type: ignore

    def test_obtain_token_wrong_password(self):
        """Test obtaining token with wrong password."""
        data = {
            'username': 'testuser',
            'password': 'wrongpassword'
        }
        response = self.client.post('/api/token/', data)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_refresh_token(self):
        """Test refreshing access token."""
        # First obtain token
        login_data = {
            'username': 'testuser',
            'password': 'test123'
        }
        login_response = self.client.post('/api/token/', login_data)
        refresh_token = login_response.data['refresh'] # type: ignore
        
        # Then refresh
        response = self.client.post('/api/token/refresh/', {'refresh': refresh_token})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('access', response.data) # type: ignore

    def test_refresh_rotates_and_blacklists_old_token(self):
        """Test refresh returns a new refresh token and blocks the old one."""
        login_response = self.client.post('/api/token/', {
            'username': 'testuser',
            'password': 'test123',
        })
        old_refresh = login_response.data['refresh'] # type: ignore

        response = self.client.post('/api/token/refresh/', {'refresh': old_refresh})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        new_refresh = response.data['refresh'] # type: ignore
        self.assertNotEqual(new_refresh, old_refresh)

        response = self.client.post('/api/token/refresh/', {'refresh': old_refresh})
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

        response = self.client.post('/api/token/refresh/', {'refresh': new_refresh})
        self.assertEqual(response.status_code, status.HTTP_200_OK)


class LogoutAPITestCase(TestCase):
    """Test cases for the logout endpoint."""

    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(username='testuser', password='test123')
        login_response = self.client.post('/api/token/', {
            'username': 'testuser',
            'password': 'test123',
        })
        self.access = login_response.data['access'] # type: ignore
        self.refresh = login_response.data['refresh'] # type: ignore

    def auth_client(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.access}')

    def test_logout_blacklists_refresh_token(self):
        """Test logout blocks the refresh token from further use."""
        self.auth_client()
        response = self.client.post('/auth/logout/', {'refresh': self.refresh})
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

        self.client.credentials()
        response = self.client.post('/api/token/refresh/', {'refresh': self.refresh})
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_logout_requires_refresh_token(self):
        """Test logout with no refresh token in the body."""
        self.auth_client()
        response = self.client.post('/auth/logout/', {})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_logout_rejects_invalid_token(self):
        """Test logout with a malformed or non-string refresh token."""
        self.auth_client()
        for token in ('not-a-token', 123):
            with self.subTest(token=token):
                response = self.client.post('/auth/logout/', {'refresh': token}, format='json')
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_logout_requires_authentication(self):
        """Test logout without an access token."""
        response = self.client.post('/auth/logout/', {'refresh': self.refresh})
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_schema_lists_refresh_field_for_logout(self):
        """Test the OpenAPI schema shows the refresh field in the logout body."""
        from drf_spectacular.generators import SchemaGenerator

        schema = SchemaGenerator().get_schema(request=None, public=True)
        operation = schema['paths']['/auth/logout/']['post']
        body_schema = operation['requestBody']['content']['application/json']['schema']
        schema_name = body_schema['$ref'].split('/')[-1]
        properties = schema['components']['schemas'][schema_name]['properties']
        self.assertIn('refresh', properties)
