from .serializers import UserProfileSerializer, UserPostsSerializer, PrivateProfileSerializer
from django.db.models import Count, Prefetch, Subquery, OuterRef, IntegerField
from django.db.models.functions import Coalesce
from .models import Profile
from core.models import Post, User, Like, Saved, Following
from rest_framework import generics
from rest_framework.permissions import IsAuthenticated
from rest_framework.pagination import PageNumberPagination
from django.shortcuts import get_object_or_404
from core.throttling import ReadThrottleMixin
from api.tasks import schedule_post_successful_email


def visible_posts_count(user):
    """Return an annotation with the number of posts the user can see."""
    visible_posts = Post.objects.visible_to(user).filter(
        user=OuterRef('user')
    ).order_by().values('user').annotate(total=Count('pk')).values('total')
    return Coalesce(
        Subquery(visible_posts, output_field=IntegerField()),
        0,
    )


class UsersProfileList(generics.ListAPIView):
    """List all user profiles except the current user."""
    throttle_scope = 'profiles'
    serializer_class = UserProfileSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = PageNumberPagination

    def get_queryset(self): # type: ignore
        """Get all profiles excluding the current user."""
        return Profile.objects.exclude(user=self.request.user).annotate(
            total_posts=visible_posts_count(self.request.user),
            following=Count('user__follower', distinct=True),
            followers=Count('user__followed', distinct=True),
        ).select_related('user'
                         ).prefetch_related(
                             Prefetch('user__follower',
                                       queryset=Following.objects.filter(following=self.request.user),
                                       to_attr='following_me',
                                       ),
                            Prefetch('user__followed',
                                      queryset=Following.objects.filter(follower=self.request.user),
                                      to_attr='followed_by_me'
                                      ),
                         ).order_by('-user__date_joined')


class RetrieveUsersProfile(ReadThrottleMixin, generics.RetrieveAPIView):
    """Retrieve a specific user's profile."""
    serializer_class = UserProfileSerializer
    permission_classes = [IsAuthenticated]
    lookup_field = 'user__id'
    lookup_url_kwarg = 'user_id'

    def get_queryset(self): # type: ignore
        return Profile.objects.annotate(
            total_posts=visible_posts_count(self.request.user),
            following=Count('user__follower', distinct=True),
            followers=Count('user__followed', distinct=True),
        ).select_related('user'
                         ).prefetch_related(
                             Prefetch('user__follower',
                                       queryset=Following.objects.filter(following=self.request.user),
                                       to_attr='following_me',
                                       ),
                            Prefetch('user__followed',
                                      queryset=Following.objects.filter(follower=self.request.user),
                                      to_attr='followed_by_me'
                                      ),
                         )


class RetrieveLoggedUserProfile(ReadThrottleMixin, generics.RetrieveUpdateAPIView):
    """Retrieve or update the current user's profile."""
    write_throttle_scope = 'writes'
    serializer_class = PrivateProfileSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self): # type: ignore
        profile = self.request.user.profile  # type: ignore
        return Profile.objects.annotate(
            total_posts=visible_posts_count(self.request.user),
            followers=Count('user__followed', distinct=True),
            following=Count('user__follower', distinct=True),
        ).get(pk=profile.pk)


class LoggedUserPostsListCreate(ReadThrottleMixin, generics.ListCreateAPIView):
    """List all posts by the current user or create a new post."""
    write_throttle_scope = 'posts'
    serializer_class = UserPostsSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = PageNumberPagination

    def get_queryset(self): # type: ignore
        """Get all posts for the current user."""
        return Post.objects.visible_to(self.request.user).filter(user=self.request.user).select_related(
            'user'
            ).annotate(
            total_likes = Count('likes', distinct=True),
            total_comments = Count('comments', distinct=True)            
        ).prefetch_related(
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
            ).order_by('-created_at')
    
    def perform_create(self, serializer):
        post = serializer.save(user=self.request.user)
        schedule_post_successful_email(post.post_id, self.request.user.email)


class UserPostsListAPIView(ReadThrottleMixin, generics.ListAPIView):
    """List all posts by a specific user."""
    serializer_class = UserPostsSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = PageNumberPagination

    def get_queryset(self): # type: ignore
        """Get all posts for a specific user."""
        user = get_object_or_404(User, id=self.kwargs['user_id'])
        return Post.objects.visible_to(self.request.user).filter(user=user).select_related(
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
        ).order_by('-created_at')