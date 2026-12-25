from rest_framework import generics
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.pagination import PageNumberPagination
from django.shortcuts import get_object_or_404
from django.db import transaction
from core.models import Post, Like, Comment, User, Following, Saved
from .serializers import LikeSerializer, CommentSerializer, FollowSerializer, UserSerializer, SavedPostsSerializer
from api.filters import UserFilter
from core.throttling import ReadThrottleMixin


class ToggleLikeAPIView(generics.GenericAPIView):
    """Toggle like status on a post."""
    serializer_class = LikeSerializer
    permission_classes = [IsAuthenticated]
    throttle_scope = 'writes'

    def post(self, request, post_id):
        """Create or delete a like."""
        with transaction.atomic():
            post = get_object_or_404(
                Post.objects.select_for_update().visible_to(request.user),
                post_id=post_id,
            )
            like = Like.objects.filter(user=request.user, post=post)

            if like.exists():
                like.delete()
                return Response({'liked': False})
            Like.objects.create(user=request.user, post=post)
            return Response({'liked': True})


class CommentPostAPIView(ReadThrottleMixin, generics.ListCreateAPIView):
    """List all comments on a post or create a new comment."""
    write_throttle_scope = 'writes'
    serializer_class = CommentSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = PageNumberPagination

    def get_post(self):
        """Get the post from the URL if the user can see it."""
        return get_object_or_404(
            Post.objects.visible_to(self.request.user),
            post_id=self.kwargs['post_id'],
        )

    def get_queryset(self): # type: ignore
        """Get all comments for a specific post."""
        post = self.get_post()
        return Comment.objects.filter(post=post).select_related('user').order_by('-created_at')
    
    def perform_create(self, serializer):
        """Create comment and associate it with the post and user."""
        post = self.get_post()
        return serializer.save(post=post, user=self.request.user)

    
class ToggleFollowAPIView(generics.GenericAPIView):
    """Toggle follow status on a user."""
    serializer_class = FollowSerializer
    permission_classes = [IsAuthenticated]
    throttle_scope = 'writes'
    
    def post(self, request, id):
        """Create or delete a follow relationship."""
        with transaction.atomic():
            user = get_object_or_404(User.objects.select_for_update(), id=id)

            if request.user == user:
                return Response({'detail': 'Users cannot follow themselves'}, status=400)

            following = Following.objects.filter(follower=request.user, following=user)

            if following.exists():
                following.delete()
                return Response({'following': False})
            Following.objects.create(follower=request.user, following=user)
            return Response({'following': True})

        
class FollowersListAPIView(ReadThrottleMixin, generics.ListAPIView):
    """List all followers of the current user."""
    serializer_class = UserSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = PageNumberPagination
    filterset_class = UserFilter

    def get_queryset(self): # type: ignore
        """Get all users following the current user."""
        followers = Following.objects.filter(following=self.request.user).values_list('follower', flat=True)
        return User.objects.filter(id__in=followers).select_related('profile').order_by('id')


class FollowingListAPIView(ReadThrottleMixin, generics.ListAPIView):
    """List all users that the current user is following."""
    serializer_class = UserSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = PageNumberPagination
    filterset_class = UserFilter

    def get_queryset(self): # type: ignore
        """Get all users followed by the current user."""
        following = Following.objects.filter(follower=self.request.user).values_list('following', flat=True)
        return User.objects.filter(id__in=following).select_related('profile').order_by('id')

    
class ToggleSaveAPIView(generics.GenericAPIView):
    """Toggle save status on a post."""
    serializer_class = SavedPostsSerializer
    permission_classes = [IsAuthenticated]
    throttle_scope = 'writes'

    def post(self, request, post_id):
        """Create or delete a saved post."""
        with transaction.atomic():
            post = get_object_or_404(
                Post.objects.select_for_update().visible_to(request.user),
                post_id=post_id,
            )
            save = Saved.objects.filter(user=request.user, post=post)

            if save.exists():
                save.delete()
                return Response({'saved': False})
            Saved.objects.create(user=request.user, post=post)
            return Response({'saved': True})