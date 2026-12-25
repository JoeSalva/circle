from .serializers import SignUpSerializer
from core.models import User
from rest_framework import generics
from rest_framework.permissions import AllowAny
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView


class UserSignUpAPIView(generics.CreateAPIView):
    queryset = User.objects.all()
    serializer_class = SignUpSerializer
    permission_classes = [AllowAny]
    throttle_scope = 'signup'


class LoginAPIView(TokenObtainPairView):
    """Log in and return JWT access and refresh tokens."""
    throttle_scope = 'login'


class RefreshTokenAPIView(TokenRefreshView):
    """Return a new access token from a refresh token."""
    throttle_scope = 'auth'
