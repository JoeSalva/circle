from django.urls import path
from .views import UserSignUpAPIView, LoginAPIView, RefreshTokenAPIView

urlpatterns = [
    #Sign-up
    path('auth/signup/', UserSignUpAPIView.as_view(), name='sign_up'),

    #Simple-Jwt
    path('api/token/', LoginAPIView.as_view(), name='token_obtain_pair'),
    path('api/token/refresh/', RefreshTokenAPIView.as_view(), name='token_refresh'),
]
