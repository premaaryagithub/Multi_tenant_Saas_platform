"""Task ViewSet — tenant-scoped task CRUD, Kanban actions, comments, and analytics."""

from django.conf import settings
from django.core.cache import cache
from django.db.models import Count
from django.shortcuts import get_object_or_404
from django.utils import timezone

from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from core.permissions import (
    IsOrgMember,
    IsOrgManager,
    RoleChoices,
    get_user_membership,
)

from .cache import analytics_cache_key
from .models import ActivityLog, Comment, SubTask, Task
from .serializers import (
    ActivityLogSerializer,
    CommentSerializer,
    SubTaskSerializer,
    TaskListSerializer,
    TaskSerializer,
    TaskStatusUpdateSerializer,
)


class TaskViewSet(viewsets.ModelViewSet):
    """
    CRUD for tasks scoped to current org.

    - List/Retrieve: any org member
    - Create: Manager+
    - Update/Delete:
        - Admin+ or Manager+ can update any task in org
        - Members can update tasks assigned to them

    Additional actions:
    - PATCH /tasks/{id}/move/            (kanban drag+drop)
    - GET/POST /tasks/{id}/comments/
    - POST /tasks/{id}/subtasks/
    - PATCH /tasks/{id}/subtasks/{sid}/
    - GET /tasks/activity/
    - GET /tasks/analytics/             (cached)
    """

    permission_classes = [permissions.IsAuthenticated, IsOrgMember]
    filterset_fields = ['status', 'priority', 'project', 'assignee']
    search_fields = ['title', 'description']
    ordering_fields = ['created_at', 'updated_at', 'due_date', 'priority', 'position']

    def get_serializer_class(self):
        if self.action == 'list':
            return TaskListSerializer
        return TaskSerializer

    def get_queryset(self):
        org = self.request.org
        if org is None:
            return Task.objects.none()
        return (
            Task.objects.filter(project__organization=org)
            .select_related('project', 'assignee', 'created_by', 'project__organization')
            .prefetch_related('subtasks', 'comments')
        )

    def get_permissions(self):
        if self.action == 'create':
            return [permissions.IsAuthenticated(), IsOrgManager()]
        return super().get_permissions()

    def _can_write_task(self, request, task: Task) -> bool:
        m = get_user_membership(request)
        if m is None:
            return False
        if RoleChoices.gte(m.role, RoleChoices.MANAGER):
            return True
        return task.assignee_id == request.user.id

    def update(self, request, *args, **kwargs):
        task = self.get_object()
        if not self._can_write_task(request, task):
            return Response({'detail': 'Not allowed.'}, status=status.HTTP_403_FORBIDDEN)
        return super().update(request, *args, **kwargs)

    def partial_update(self, request, *args, **kwargs):
        task = self.get_object()
        if not self._can_write_task(request, task):
            return Response({'detail': 'Not allowed.'}, status=status.HTTP_403_FORBIDDEN)
        return super().partial_update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        task = self.get_object()
        m = get_user_membership(request)
        if m is None or not RoleChoices.gte(m.role, RoleChoices.MANAGER):
            return Response({'detail': 'Manager or higher role required.'}, status=status.HTTP_403_FORBIDDEN)
        return super().destroy(request, *args, **kwargs)

    def perform_create(self, serializer):
        task = serializer.save(created_by=self.request.user)
        self._log(
            action='task.created',
            entity_type='task',
            entity_id=str(task.id),
            entity_name=task.title,
            metadata={'project_id': str(task.project_id)},
        )

    def perform_update(self, serializer):
        task = serializer.save()
        self._log(
            action='task.updated',
            entity_type='task',
            entity_id=str(task.id),
            entity_name=task.title,
            metadata={},
        )

    def _log(self, action: str, entity_type: str, entity_id: str, entity_name: str = '', metadata=None):
        org = self.request.org
        if org is None:
            return
        ActivityLog.objects.create(
            organization=org,
            user=self.request.user if self.request.user.is_authenticated else None,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            entity_name=entity_name or '',
            metadata=metadata or {},
        )

    @action(detail=True, methods=['patch'], url_path='move')
    def move(self, request, pk=None):
        """PATCH /tasks/{id}/move/ — kanban drag-and-drop status/position."""
        task = self.get_object()
        if not self._can_write_task(request, task):
            return Response({'detail': 'Not allowed.'}, status=status.HTTP_403_FORBIDDEN)

        serializer = TaskStatusUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        task.status = serializer.validated_data['status']
        if 'position' in serializer.validated_data:
            task.position = serializer.validated_data['position']
        task.save(update_fields=['status', 'position', 'updated_at'])

        self._log(
            action='task.moved',
            entity_type='task',
            entity_id=str(task.id),
            entity_name=task.title,
            metadata={'status': task.status, 'position': task.position},
        )
        return Response(TaskSerializer(task, context={'request': request}).data)

    @action(detail=True, methods=['get', 'post'], url_path='comments')
    def comments(self, request, pk=None):
        """GET/POST /tasks/{id}/comments/"""
        task = self.get_object()

        if request.method == 'GET':
            qs = task.comments.select_related('author').order_by('created_at')
            return Response(CommentSerializer(qs, many=True, context={'request': request}).data)

        if not self._can_write_task(request, task):
            return Response({'detail': 'Not allowed.'}, status=status.HTTP_403_FORBIDDEN)

        body = request.data.get('body', '').strip()
        if not body:
            return Response({'detail': 'body is required.'}, status=status.HTTP_400_BAD_REQUEST)

        comment = Comment.objects.create(task=task, author=request.user, body=body)
        self._log(
            action='comment.created',
            entity_type='comment',
            entity_id=str(comment.id),
            entity_name=(body[:120] if body else ''),
            metadata={'task_id': str(task.id)},
        )
        return Response(CommentSerializer(comment, context={'request': request}).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['post'], url_path='subtasks')
    def create_subtask(self, request, pk=None):
        """POST /tasks/{id}/subtasks/"""
        task = self.get_object()
        if not self._can_write_task(request, task):
            return Response({'detail': 'Not allowed.'}, status=status.HTTP_403_FORBIDDEN)

        title = request.data.get('title', '').strip()
        if not title:
            return Response({'detail': 'title is required.'}, status=status.HTTP_400_BAD_REQUEST)

        subtask = SubTask.objects.create(task=task, title=title)
        self._log(
            action='subtask.created',
            entity_type='subtask',
            entity_id=str(subtask.id),
            entity_name=subtask.title,
            metadata={'task_id': str(task.id)},
        )
        return Response(SubTaskSerializer(subtask).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['patch'], url_path='subtasks/(?P<subtask_id>[^/.]+)')
    def update_subtask(self, request, pk=None, subtask_id=None):
        """PATCH /tasks/{id}/subtasks/{subtask_id}/"""
        task = self.get_object()
        if not self._can_write_task(request, task):
            return Response({'detail': 'Not allowed.'}, status=status.HTTP_403_FORBIDDEN)

        subtask = get_object_or_404(SubTask, id=subtask_id, task=task)
        serializer = SubTaskSerializer(subtask, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()

        self._log(
            action='subtask.updated',
            entity_type='subtask',
            entity_id=str(subtask.id),
            entity_name=subtask.title,
            metadata={'task_id': str(task.id)},
        )
        return Response(SubTaskSerializer(subtask).data)

    @action(detail=False, methods=['get'], url_path='activity')
    def activity(self, request):
        """GET /tasks/activity/ — org-wide activity feed."""
        org = request.org
        if org is None:
            return Response([])

        qs = (
            ActivityLog.objects.filter(organization=org)
            .select_related('user')
            .order_by('-created_at')
        )
        page = self.paginate_queryset(qs)
        if page is not None:
            return self.get_paginated_response(ActivityLogSerializer(page, many=True).data)
        return Response(ActivityLogSerializer(qs, many=True).data)

    @action(detail=False, methods=['get'], url_path='analytics')
    def analytics(self, request):
        """GET /tasks/analytics/ — cached org dashboard stats."""
        org = request.org
        if org is None:
            return Response({}, status=status.HTTP_400_BAD_REQUEST)

        cache_key = analytics_cache_key(org.id)
        cached = cache.get(cache_key)
        if cached is not None:
            return Response(cached)

        tasks_qs = Task.objects.filter(project__organization=org).select_related('project')

        tasks_per_project = (
            tasks_qs.values('project_id', 'project__name')
            .annotate(count=Count('id'))
            .order_by('-count')
        )

        completed_per_user = (
            tasks_qs.filter(status='done', assignee__isnull=False)
            .values('assignee_id', 'assignee__email')
            .annotate(count=Count('id'))
            .order_by('-count')
        )

        today = timezone.now().date()
        overdue_count = tasks_qs.filter(due_date__lt=today).exclude(status='done').count()

        total = tasks_qs.count()
        done = tasks_qs.filter(status='done').count()
        completion_percentage = round((done / total) * 100, 1) if total else 0

        payload = {
            'tasks_per_project': list(tasks_per_project),
            'tasks_completed_per_user': list(completed_per_user),
            'overdue_tasks': overdue_count,
            'completion_percentage': completion_percentage,
        }

        cache_timeout = getattr(settings, 'CACHE_TIMEOUT_DASHBOARD', 300)
        cache.set(cache_key, payload, timeout=cache_timeout)
        return Response(payload)
