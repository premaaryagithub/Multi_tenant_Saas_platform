"""URL routes for the organizations app."""
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import OrganizationViewSet, AcceptInvitationView, CurrentMembershipView

router = DefaultRouter()
router.register(r'', OrganizationViewSet, basename='organization')

urlpatterns = [
    path('current/membership/', CurrentMembershipView.as_view(), name='current-membership'),
    path('invitations/<uuid:token>/accept/', AcceptInvitationView.as_view(), name='invite-accept'),
    path('', include(router.urls)),
]
