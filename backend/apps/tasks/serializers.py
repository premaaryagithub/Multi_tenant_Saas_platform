"""
Serializers for Task, SubTask, Comment, and ActivityLog.
"""
from rest_framework import serializers
from django.contrib.auth import get_user_model

from .models import Task, SubTask, Comment, ActivityLog
from apps.accounts.serializers import UserSerializer
from apps.projects.models import Project
from apps.organizations.models import Membership

User = get_user_model()


class SubTaskSerializer(serializers.ModelSerializer):
    class Meta:
        model = SubTask
        fields = ('id', 'title', 'is_completed', 'created_at')
        read_only_fields = ('id', 'created_at')


class CommentSerializer(serializers.ModelSerializer):
    author = UserSerializer(read_only=True)

    class Meta:
        model = Comment
        fields = ('id', 'author', 'body', 'is_edited', 'created_at', 'updated_at')
        read_only_fields = ('id', 'author', 'is_edited', 'created_at', 'updated_at')


class TaskSerializer(serializers.ModelSerializer):
    project = serializers.PrimaryKeyRelatedField(read_only=True)
    project_id = serializers.UUIDField(write_only=True, required=False)
    assignee = UserSerializer(read_only=True)
    assignee_id = serializers.UUIDField(write_only=True, allow_null=True, required=False)
    created_by = UserSerializer(read_only=True)
    subtasks = SubTaskSerializer(many=True, read_only=True)
    comment_count = serializers.SerializerMethodField()
    is_overdue = serializers.ReadOnlyField()

    class Meta:
        model = Task
        fields = (
            'id', 'project', 'project_id', 'title', 'description', 'status', 'priority',
            'assignee', 'assignee_id', 'created_by', 'due_date', 'position',
            'subtasks', 'comment_count', 'is_overdue', 'created_at', 'updated_at'
        )
        read_only_fields = ('id', 'created_by', 'created_at', 'updated_at')

    def validate(self, attrs):
        request = self.context.get('request')
        org = getattr(request, 'org', None) if request else None

        project_id = attrs.get('project_id')
        if self.instance is None and project_id is None:
            raise serializers.ValidationError({'project_id': 'This field is required.'})
        if project_id is not None:
            if self.instance is not None:
                raise serializers.ValidationError({'project_id': 'Project cannot be changed.'})
            if org is None:
                raise serializers.ValidationError({'project_id': 'Organization context missing.'})
            if not Project.objects.filter(id=project_id, organization=org).exists():
                raise serializers.ValidationError({'project_id': 'Invalid project for this organization.'})

        assignee_id = attrs.get('assignee_id', serializers.empty)
        if assignee_id is not serializers.empty and assignee_id is not None:
            if org is None:
                raise serializers.ValidationError({'assignee_id': 'Organization context missing.'})
            if not Membership.objects.filter(
                organization=org,
                user_id=assignee_id,
                is_active=True,
            ).exists():
                raise serializers.ValidationError({'assignee_id': 'Assignee must be an active org member.'})

        return attrs

    def create(self, validated_data):
        project_id = validated_data.pop('project_id', None)
        assignee_id = validated_data.pop('assignee_id', None)

        if project_id is not None:
            validated_data['project'] = Project.objects.get(id=project_id)
        if assignee_id is not None:
            validated_data['assignee_id'] = assignee_id

        return super().create(validated_data)

    def update(self, instance, validated_data):
        validated_data.pop('project_id', None)

        assignee_id = validated_data.pop('assignee_id', serializers.empty)
        if assignee_id is not serializers.empty:
            instance.assignee_id = assignee_id

        return super().update(instance, validated_data)

    def get_comment_count(self, obj):
        if hasattr(obj, '_prefetched_objects_cache') and 'comments' in obj._prefetched_objects_cache:
            return len(obj._prefetched_objects_cache['comments'])
        return obj.comments.count()


class TaskListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for Kanban board columns."""
    assignee = UserSerializer(read_only=True)
    is_overdue = serializers.ReadOnlyField()

    class Meta:
        model = Task
        fields = ('id', 'title', 'status', 'priority', 'assignee', 'due_date', 'position', 'is_overdue')


class TaskStatusUpdateSerializer(serializers.Serializer):
    """Used for drag-and-drop status changes on the Kanban board."""
    status = serializers.ChoiceField(choices=Task.STATUS_CHOICES)
    position = serializers.IntegerField(min_value=0, required=False)


class ActivityLogSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)

    class Meta:
        model = ActivityLog
        fields = ('id', 'user', 'action', 'entity_type', 'entity_id', 'entity_name', 'metadata', 'created_at')
        read_only_fields = ('__all__',)
