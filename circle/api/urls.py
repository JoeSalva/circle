from django.urls import path
from .views import (
    PostDetailAPIView, PostListCreateAPIView, FollowingPostsListAPIView,
    LikedPostsListAPIView, SavedPostsListAPIView, APISchemaView, APISwaggerView, APIRedocView,
)

urlpatterns = [
    path('posts/<uuid:post_id>', PostDetailAPIView.as_view(), name='post'),
    path('posts/', PostListCreateAPIView.as_view(), name='add_post'),
    path('following/posts/', FollowingPostsListAPIView.as_view(), name='friend_posts'),
    path('liked/posts/', LikedPostsListAPIView.as_view(), name='liked_posts'),
    path('saved/posts/', SavedPostsListAPIView.as_view(), name='saved_posts'),

    #Schema/Documentation
    path('circle/schema/', APISchemaView.as_view(), name='schema'),
    path('circle/schema/swagger-ui/', APISwaggerView.as_view(url_name='schema'), name='swagger-ui'),
    path('circle/schema/redoc/', APIRedocView.as_view(url_name='schema'), name='redoc'),
]
