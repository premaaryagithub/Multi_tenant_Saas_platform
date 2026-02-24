"""
Task, SubTask, Comment, and ActivityLog models.
Core domain entities for the project management platform.
All tasks are scoped to a Project (which is scoped to an Organization).
"""
import uuid
from django.db import models
from django.conf import settings
from django.utils import timezone


class Task(models.Model):
    STATUS_CHOICES = [
        ('todo',        'Todo'),
        ('in_progress', 'In Progress'),
        ('in_review',   'In Review'),
        ('done',        'Done'),
    ]
    PRIORITY_CHOICES = [
        ('low',    'Low'),
        ('medium', 'Medium'),
        ('high',   'High'),
        ('urgent', 'Urgent'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(
        'projects.Project',
        on_delete=models.CASCADE,
        related_name='tasks',
        db_index=True,
    )
    title = models.CharField(max_length=500)
    description = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='todo', db_index=True)
    priority = models.CharField(max_length=10, choices=PRIORITY_CHOICES, default='medium', db_index=True)
    assignee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='assigned_tasks',
        db_index=True,
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='created_tasks'
    )
    due_date = models.DateField(null=True, blank=True, db_index=True)
    position = models.PositiveIntegerField(default=0, db_index=True)  # For Kanban ordering
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['position', '-created_at']
        indexes = [
            models.Index(fields=['project', 'status']),
            models.Index(fields=['project', 'assignee']),
            models.Index(fields=['project', 'priority']),
            models.Index(fields=['due_date', 'status']),
        ]

    def __str__(self):
        return f'[{self.status.upper()}] {self.title}'

    @property
    def is_overdue(self):
        if self.due_date and self.status != 'done':
            return self.due_date < timezone.now().date()
        return False


class SubTask(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name='subtasks')
    title = models.CharField(max_length=300)
    is_completed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f'{"✓" if self.is_completed else "○"} {self.title}'


class Comment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name='comments', db_index=True)
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='comments'
    )
    body = models.TextField()
    is_edited = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f'Comment by {self.author} on Task {self.task_id}'


class ActivityLog(models.Model):
    """Append-only audit trail for all major actions in an org."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        'organizations.Organization',
        on_delete=models.CASCADE,
        related_name='activity_logs',
        db_index=True,
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='activity_logs'
    )
    action = models.CharField(max_length=100, db_index=True)  # e.g. 'task.created', 'task.status_changed'
    entity_type = models.CharField(max_length=50, db_index=True)  # 'task', 'project', 'comment'
    entity_id = models.CharField(max_length=100)
    entity_name = models.CharField(max_length=500, blank=True)
    metadata = models.JSONField(default=dict, blank=True)  # Extra context (old/new values etc.)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['organization', 'entity_type']),
            models.Index(fields=['organization', 'created_at']),
        ]

    def __str__(self):
        return f'{self.action} by {self.user} @ {self.created_at}'
