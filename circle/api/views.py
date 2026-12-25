from rest_framework import generics, filters, status
from rest_framework.response import Response
from django.db.models import Prefetch, Count
from .serializers import PostSerializer, SinglePostSerializer
from core.models import Post, Following, Like, Saved
from rest_framework.permissions import IsAuthenticated, AllowAny
from .permissions import IsOwnerOrReadOnly
from rest_framework.pagination import PageNumberPagination
from .filters import PostFilter
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView
from api.tasks import send_post_successful_email
from core.throttling import ReadThrottleMixin


class PostDetailAPIView(ReadThrottleMixin, generics.RetrieveUpdateDestroyAPIView):
    """Retrieve, update, or delete a specific post."""
    write_throttle_scope = 'posts'
    serializer_class = SinglePostSerializer
    lookup_field = 'post_id'
    
    def get_queryset(self):  # type: ignore
        queryset = Post.objects.visible_to(
            self.request.user
        ).select_related(
            'user'
        ).annotate(
            total_likes=Count('likes', distinct=True),
            total_comments=Count('comments', distinct=True),
            total_saves=Count('saved', distinct=True)
        )

        if self.request.method == "GET" and self.request.user.is_authenticated:
            queryset = queryset.prefetch_related(
                Prefetch(
                    'likes',
                    queryset=Like.objects.filter(user=self.request.user),
                    to_attr='user_likes'
                ),
                Prefetch(
                    'saved',
                    queryset=Saved.objects.filter(user=self.request.user),
                    to_attr='user_saved'
                )
            )
        return queryset
    
    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        instance.delete()
        return Response({"Post has been deleted"}, status=status.HTTP_204_NO_CONTENT)

    def get_permissions(self):
        self.permission_classes = [AllowAny]
        if self.request.method in ['PUT', 'PATCH', 'DELETE']:
            self.permission_classes = [IsAuthenticated, IsOwnerOrReadOnly]
        return super().get_permissions()


class PostListCreateAPIView(ReadThrottleMixin, generics.ListCreateAPIView):
    """List all posts or create a new post."""
    write_throttle_scope = 'posts'
    serializer_class = PostSerializer
    pagination_class = PageNumberPagination
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_class = PostFilter
    search_fields = ['user__username', 'post']
    ordering_fields = ['created_at']

    def get_queryset(self): # type: ignore
        queryset = Post.objects.visible_to(self.request.user).select_related(
            'user'
            ).annotate(
            total_likes = Count('likes', distinct=True),
            total_comments = Count('comments', distinct=True)            
        ).order_by('-created_at')

        if self.request.user.is_authenticated:
            queryset = queryset.prefetch_related(
            Prefetch(
                "likes",
                queryset=Like.objects.filter(user=self.request.user),
                to_attr="user_likes",
            ),
            Prefetch(
                "saved",
                queryset=Saved.objects.filter(user=self.request.user),
                to_attr="user_saved",
            ),
        )

        return queryset
    
    def get_permissions(self):
        """Allow any user to view posts, but require authentication to create."""
        if self.request.method == 'POST':
            self.permission_classes = [IsAuthenticated]
        else:
            self.permission_classes = [AllowAny]
        return super().get_permissions()
    
    def perform_create(self, serializer):
        post = serializer.save(user=self.request.user)
        send_post_successful_email.delay(post.post_id, self.request.user.email) #type:ignore

    
class FollowingPostsListAPIView(ReadThrottleMixin, generics.ListAPIView):
    """List posts from users that the current user follows."""
    serializer_class = PostSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = PageNumberPagination

    def get_queryset(self): # type: ignore
        """Get posts from users followed by the current user."""
        following = Following.objects.filter(follower=self.request.user).values_list('following', flat=True)
        return Post.objects.visible_to(self.request.user).filter(user__in=following).select_related(
            'user'
        ).annotate(
            total_likes=Count('likes', distinct=True),
            total_comments=Count('comments', distinct=True),
        ).prefetch_related(
            Prefetch(
                'likes',
                queryset=Like.objects.filter(user=self.request.user),
                to_attr='user_likes',
            ),
            Prefetch(
                'saved',
                queryset=Saved.objects.filter(user=self.request.user),
                to_attr='user_saved',
            ),
        ).order_by('-created_at')

    
class LikedPostsListAPIView(ReadThrottleMixin, generics.ListAPIView):
    """List posts that the current user has liked."""
    serializer_class = PostSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = PageNumberPagination

    def get_queryset(self): # type: ignore
        """Get posts liked by the current user."""
        return Post.objects.visible_to(self.request.user).filter(likes__user=self.request.user).annotate(
                total_likes=Count('likes', distinct=True),
                total_comments=Count('comments', distinct=True),   
            ).select_related('user').prefetch_related(
                Prefetch(
                    'likes',
                    queryset=Like.objects.filter(user=self.request.user),
                    to_attr='user_likes',
                ),
                Prefetch(
                    'saved',
                    queryset=Saved.objects.filter(user=self.request.user),
                    to_attr='user_saved',
                ),
            ).order_by('-created_at').distinct()


class SavedPostsListAPIView(ReadThrottleMixin, generics.ListAPIView):
    """List posts that the current user has saved."""
    serializer_class = PostSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = PageNumberPagination

    def get_queryset(self): # type: ignore
        """Get posts saved by the current user."""
        return Post.objects.visible_to(self.request.user).filter(saved__user=self.request.user).annotate(
                total_likes=Count('likes', distinct=True),
                total_comments=Count('comments', distinct=True),   
            ).select_related('user').prefetch_related(
                Prefetch(
                    'likes',
                    queryset=Like.objects.filter(user=self.request.user),
                    to_attr='user_likes',
                ),
                Prefetch(
                    'saved',
                    queryset=Saved.objects.filter(user=self.request.user),
                    to_attr='user_saved',
                ),
            ).order_by('-created_at').distinct()

class APISchemaView(SpectacularAPIView):
    """OpenAPI schema."""
    throttle_scope = 'docs'


class APISwaggerView(SpectacularSwaggerView):
    """Swagger UI."""
    throttle_scope = 'docs'


class APIRedocView(SpectacularRedocView):
    """ReDoc UI."""
    throttle_scope = 'docs'
