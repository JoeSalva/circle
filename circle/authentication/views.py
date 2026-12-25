from .serializers import SignUpSerializer
from core.models import User
from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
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
    """Return a new access and refresh token from a refresh token."""
    throttle_scope = 'auth'


class LogoutAPIView(generics.GenericAPIView):
    """Log out by blacklisting the refresh token."""
    permission_classes = [IsAuthenticated]
    throttle_scope = 'auth'

    def post(self, request):
        token = request.data.get('refresh')
        if not isinstance(token, str) or not token:
            return Response(
                {'refresh': ['This field is required.']},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            RefreshToken(token).blacklist()
        except TokenError:
            return Response(
                {'detail': 'Invalid or expired token.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(status=status.HTTP_204_NO_CONTENT)
