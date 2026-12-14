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
from django.db import transaction
from django.utils import timezone

from .models import Organization, Membership, Invitation
from .serializers import (
    OrganizationSerializer, MembershipSerializer,
    SendInvitationSerializer, InvitationSerializer, UpdateRoleSerializer
)
from .tasks import send_invitation_email
from core.middleware import parse_uuid
from core.permissions import IsOrgAdmin, IsOrgOwner, IsOrgMember, RoleChoices, get_user_membership

User = get_user_model()


def _role_grant_error(actor, new_role, target=None):
    """
    Return (message, status) if `actor` may not give `new_role`
    (to `target`, if given), else None.
    """
    if new_role == RoleChoices.OWNER:
        return 'The owner role cannot be granted.', status.HTTP_400_BAD_REQUEST
    if not RoleChoices.gte(actor.role, new_role):
        return 'You cannot grant a role higher than your own.', status.HTTP_403_FORBIDDEN
    if target is not None and not RoleChoices.gte(actor.role, target.role):
        return 'You cannot manage a member whose role is higher than yours.', status.HTTP_403_FORBIDDEN
    return None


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

    def check_permissions(self, request):
        # Role checks on /organizations/{id}/... must use the organization in
        # the URL. Without this they used the X-Org-Id header (or the user's
        # latest membership), so an owner of one organization passed admin and
        # owner checks on any other organization they were merely a member of.
        pk = self.kwargs.get('pk')
        if pk is not None:
            org_id = parse_uuid(pk)
            request._request.org = (
                Organization.objects.filter(id=org_id).first() if org_id else None
            )
            request.__dict__.pop('_cached_membership', None)
            request._request.__dict__.pop('_cached_membership', None)
        super().check_permissions(request)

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
        membership = get_object_or_404(
            Membership, organization=org, user_id=parse_uuid(user_id), is_active=True)
        # Protect against demoting the owner
        if membership.role == 'owner' and serializer.validated_data['role'] != 'owner':
            return Response({'detail': 'Cannot change the owner role.'}, status=status.HTTP_400_BAD_REQUEST)
        error = _role_grant_error(
            get_user_membership(request), serializer.validated_data['role'], target=membership)
        if error:
            return Response({'detail': error[0]}, status=error[1])
        membership.role = serializer.validated_data['role']
        membership.save()
        return Response(MembershipSerializer(membership).data)

    @action(detail=True, methods=['delete'], url_path='members/(?P<user_id>[^/.]+)',
            permission_classes=[permissions.IsAuthenticated, IsOrgAdmin])
    def remove_member(self, request, pk=None, user_id=None):
        """DELETE /organizations/{id}/members/{user_id}/"""
        org = self.get_object()
        membership = get_object_or_404(
            Membership, organization=org, user_id=parse_uuid(user_id), is_active=True)
        if membership.role == 'owner':
            return Response({'detail': 'Cannot remove the organization owner.'}, status=status.HTTP_400_BAD_REQUEST)
        actor = get_user_membership(request)
        if not RoleChoices.gte(actor.role, membership.role):
            return Response(
                {'detail': 'You cannot remove a member whose role is higher than yours.'},
                status=status.HTTP_403_FORBIDDEN,
            )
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
        error = _role_grant_error(get_user_membership(request), serializer.validated_data['role'])
        if error:
            return Response({'detail': error[0]}, status=error[1])
        invite = Invitation.objects.create(
            organization=org,
            invited_by=request.user,
            email=serializer.validated_data['email'],
            role=serializer.validated_data['role'],
        )
        # Dispatch email asynchronously, only once the invitation is saved
        transaction.on_commit(lambda: send_invitation_email.delay(str(invite.id)))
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
        if invite.email.lower() != request.user.email.lower():
            return Response(
                {'detail': 'This invitation is not for your email address.'},
                status=status.HTTP_403_FORBIDDEN
            )
        with transaction.atomic():
            membership, created = Membership.objects.get_or_create(
                user=request.user,
                organization=invite.organization,
                defaults={'role': invite.role}
            )
            if not created and not membership.is_active:
                # A removed member who is re-invited gets the invited role,
                # not the role they had before they were removed.
                membership.is_active = True
                membership.role = invite.role
                membership.save(update_fields=['is_active', 'role'])

            invite.status = 'accepted'
            invite.save(update_fields=['status'])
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
