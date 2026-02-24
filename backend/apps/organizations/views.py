"""
Organization ViewSets: create/list orgs, manage members, send invitations.
All queries are tenant-scoped.
"""
from rest_framework import generics, status, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet, ViewSet
from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404
from django.utils import timezone

from .models import Organization, Membership, Invitation
from .serializers import (
    OrganizationSerializer, MembershipSerializer,
    SendInvitationSerializer, InvitationSerializer, UpdateRoleSerializer
)
from .tasks import send_invitation_email
from core.permissions import IsOrgAdmin, IsOrgOwner, IsOrgMember, get_user_membership

User = get_user_model()


class OrganizationViewSet(ModelViewSet):
    """
    CRUD for organizations.
    A user can only see orgs they are a member of.
    """
    serializer_class = OrganizationSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        org_ids = Membership.objects.filter(
            user=user, is_active=True
        ).values_list('organization_id', flat=True)
        return Organization.objects.filter(id__in=org_ids).select_related('owner')

    def perform_create(self, serializer):
        org = serializer.save(owner=self.request.user)
        # Auto-create Owner membership for creator
        Membership.objects.create(user=self.request.user, organization=org, role='owner')

    def get_permissions(self):
        if self.action in ('update', 'partial_update', 'destroy'):
            return [permissions.IsAuthenticated(), IsOrgOwner()]
        return [permissions.IsAuthenticated()]

    @action(detail=True, methods=['get'], permission_classes=[permissions.IsAuthenticated, IsOrgMember])
    def members(self, request, pk=None):
        """GET /organizations/{id}/members/"""
        org = self.get_object()
        memberships = org.memberships.filter(is_active=True).select_related('user')
        serializer = MembershipSerializer(memberships, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=['patch'], url_path='members/(?P<user_id>[^/.]+)/role',
            permission_classes=[permissions.IsAuthenticated, IsOrgAdmin])
    def update_member_role(self, request, pk=None, user_id=None):
        """PATCH /organizations/{id}/members/{user_id}/role/"""
        org = self.get_object()
        serializer = UpdateRoleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        membership = get_object_or_404(Membership, organization=org, user_id=user_id, is_active=True)
        # Protect against demoting the owner
        if membership.role == 'owner' and serializer.validated_data['role'] != 'owner':
            return Response({'detail': 'Cannot change the owner role.'}, status=status.HTTP_400_BAD_REQUEST)
        membership.role = serializer.validated_data['role']
        membership.save()
        return Response(MembershipSerializer(membership).data)

    @action(detail=True, methods=['delete'], url_path='members/(?P<user_id>[^/.]+)',
            permission_classes=[permissions.IsAuthenticated, IsOrgAdmin])
    def remove_member(self, request, pk=None, user_id=None):
        """DELETE /organizations/{id}/members/{user_id}/"""
        org = self.get_object()
        membership = get_object_or_404(Membership, organization=org, user_id=user_id, is_active=True)
        if membership.role == 'owner':
            return Response({'detail': 'Cannot remove the organization owner.'}, status=status.HTTP_400_BAD_REQUEST)
        membership.is_active = False
        membership.save()
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=['post'],
            permission_classes=[permissions.IsAuthenticated, IsOrgAdmin])
    def invite(self, request, pk=None):
        """POST /organizations/{id}/invite/"""
        org = self.get_object()
        serializer = SendInvitationSerializer(
            data=request.data, context={'organization': org, 'request': request}
        )
        serializer.is_valid(raise_exception=True)
        invite = Invitation.objects.create(
            organization=org,
            invited_by=request.user,
            email=serializer.validated_data['email'],
            role=serializer.validated_data['role'],
        )
        # Dispatch email asynchronously
        send_invitation_email.delay(str(invite.id))
        return Response(InvitationSerializer(invite).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['get'],
            permission_classes=[permissions.IsAuthenticated, IsOrgAdmin])
    def invitations(self, request, pk=None):
        """GET /organizations/{id}/invitations/"""
        org = self.get_object()
        invitations = org.invitations.select_related('invited_by')
        serializer = InvitationSerializer(invitations, many=True)
        return Response(serializer.data)


class AcceptInvitationView(generics.GenericAPIView):
    """
    POST /organizations/invitations/{token}/accept/
    Accepts an invitation and creates a Membership.
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, token):
        invite = get_object_or_404(Invitation, token=token)
        if not invite.is_valid:
            return Response(
                {'detail': 'Invitation is expired or already used.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        if invite.email != request.user.email:
            return Response(
                {'detail': 'This invitation is not for your email address.'},
                status=status.HTTP_403_FORBIDDEN
            )
        membership, created = Membership.objects.get_or_create(
            user=request.user,
            organization=invite.organization,
            defaults={'role': invite.role}
        )
        if not created:
            membership.is_active = True
            membership.save()

        invite.status = 'accepted'
        invite.save()
        return Response(MembershipSerializer(membership).data, status=status.HTTP_200_OK)


class CurrentMembershipView(generics.GenericAPIView):
    """GET /organizations/current/membership/ — membership (role) in current tenant."""
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        org = request.org
        if org is None:
            return Response({'detail': 'No active organization selected.'}, status=status.HTTP_400_BAD_REQUEST)
        membership = Membership.objects.filter(
            user=request.user,
            organization=org,
            is_active=True,
        ).select_related('organization', 'user').first()
        if membership is None:
            return Response({'detail': 'You are not a member of this organization.'}, status=status.HTTP_403_FORBIDDEN)
        return Response(MembershipSerializer(membership).data)
