"""
Project ViewSet — tenant-scoped CRUD + member management.
"""
from rest_framework import viewsets, status, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from django.shortcuts import get_object_or_404
from django.contrib.auth import get_user_model
from django.db.models import Count, Q

from apps.organizations.models import Membership
from core.middleware import parse_uuid

from .models import Project, ProjectMember
from .serializers import ProjectSerializer, ProjectListSerializer, ProjectMemberSerializer
from core.permissions import IsOrgMember, IsOrgManager, IsOrgAdmin, get_user_membership

User = get_user_model()


class ProjectViewSet(viewsets.ModelViewSet):
    """
    CRUD for projects scoped to the current org (request.org).
    - List/Retrieve: any org member
    - Create: Manager+
    - Update/Delete: Manager+ on this project
    """
    permission_classes = [permissions.IsAuthenticated, IsOrgMember]

    def get_permissions(self):
        # Editing or deleting a project needs Manager+, as documented above.
        if self.action in ('update', 'partial_update', 'destroy'):
            return [permissions.IsAuthenticated(), IsOrgManager()]
        return super().get_permissions()

    def get_serializer_class(self):
        if self.action == 'list':
            return ProjectListSerializer
        return ProjectSerializer

    def get_queryset(self):
        org = self.request.org
        if org is None:
            return Project.objects.none()
        return (
            Project.objects.filter(organization=org)
            .select_related('created_by', 'organization')
            .prefetch_related('project_members__user')
            # Task counts in the same query, instead of 1-2 extra queries per project
            .annotate(
                task_total=Count('tasks', distinct=True),
                task_done=Count('tasks', filter=Q(tasks__status='done'), distinct=True),
            )
        )

    def perform_create(self, serializer):
        membership = get_user_membership(self.request)
        if membership and membership.role not in ('owner', 'admin', 'manager'):
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied('Only Managers+ can create projects.')
        project = serializer.save(
            organization=self.request.org,
            created_by=self.request.user
        )
        # Auto-add creator as project lead
        ProjectMember.objects.create(project=project, user=self.request.user, role='lead')

    @action(detail=True, methods=['post'],
            permission_classes=[permissions.IsAuthenticated, IsOrgManager])
    def add_member(self, request, pk=None):
        """POST /projects/{id}/add_member/ — add a user to the project."""
        project = self.get_object()
        user_id = parse_uuid(request.data.get('user_id'))
        role = request.data.get('role', 'member')
        if role not in dict(ProjectMember.ROLE_CHOICES):
            return Response({'role': f'Must be one of: {", ".join(dict(ProjectMember.ROLE_CHOICES))}.'},
                            status=status.HTTP_400_BAD_REQUEST)
        # Only active members of this organization can be added (tenant isolation).
        membership = (
            Membership.objects.select_related('user')
            .filter(organization=project.organization, user_id=user_id, is_active=True)
            .first()
        ) if user_id else None
        if membership is None:
            return Response({'user_id': 'User must be an active member of this organization.'},
                            status=status.HTTP_400_BAD_REQUEST)
        user = membership.user
        pm, created = ProjectMember.objects.get_or_create(
            project=project, user=user, defaults={'role': role}
        )
        if not created:
            return Response({'detail': 'User is already a project member.'}, status=status.HTTP_400_BAD_REQUEST)
        return Response(ProjectMemberSerializer(pm).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['delete'], url_path='members/(?P<user_id>[^/.]+)',
            permission_classes=[permissions.IsAuthenticated, IsOrgManager])
    def remove_member(self, request, pk=None, user_id=None):
        """DELETE /projects/{id}/members/{user_id}/"""
        project = self.get_object()
        pm = get_object_or_404(ProjectMember, project=project, user_id=parse_uuid(user_id))
        pm.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
