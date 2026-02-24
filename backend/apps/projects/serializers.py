"""
Serializers for Project and ProjectMember.
"""
from rest_framework import serializers
from django.contrib.auth import get_user_model
from .models import Project, ProjectMember
from apps.accounts.serializers import UserSerializer

User = get_user_model()


class ProjectMemberSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    user_id = serializers.UUIDField(write_only=True)

    class Meta:
        model = ProjectMember
        fields = ('id', 'user', 'user_id', 'role', 'added_at')
        read_only_fields = ('id', 'added_at')


class ProjectSerializer(serializers.ModelSerializer):
    created_by = UserSerializer(read_only=True)
    members = ProjectMemberSerializer(source='project_members', many=True, read_only=True)
    task_count = serializers.SerializerMethodField()
    completion_rate = serializers.SerializerMethodField()

    class Meta:
        model = Project
        fields = (
            'id', 'name', 'description', 'status', 'created_by',
            'start_date', 'end_date', 'members', 'task_count',
            'completion_rate', 'created_at', 'updated_at'
        )
        read_only_fields = ('id', 'created_by', 'created_at', 'updated_at')

    def get_task_count(self, obj):
        if hasattr(obj, 'task_count_prefetch'):
            return obj.task_count_prefetch
        return obj.tasks.count()

    def get_completion_rate(self, obj):
        tasks = obj.tasks.all()
        total = tasks.count()
        if total == 0:
            return 0
        done = tasks.filter(status='done').count()
        return round((done / total) * 100, 1)


class ProjectListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for list views."""
    task_count = serializers.SerializerMethodField()

    class Meta:
        model = Project
        fields = ('id', 'name', 'status', 'start_date', 'end_date', 'task_count', 'created_at')

    def get_task_count(self, obj):
        return obj.tasks.count()
