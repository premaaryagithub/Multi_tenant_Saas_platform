"""
Serializers for Organization, Membership, and Invitation.
"""
from rest_framework import serializers
from django.contrib.auth import get_user_model
from django.utils.text import slugify

from .models import Organization, Membership, Invitation
from apps.accounts.serializers import UserSerializer

User = get_user_model()


class OrganizationSerializer(serializers.ModelSerializer):
    owner = UserSerializer(read_only=True)
    member_count = serializers.SerializerMethodField()

    class Meta:
        model = Organization
        fields = ('id', 'name', 'slug', 'description', 'logo', 'owner', 'member_count', 'created_at')
        read_only_fields = ('id', 'slug', 'owner', 'created_at')

    def get_member_count(self, obj):
        return obj.memberships.filter(is_active=True).count()

    def create(self, validated_data):
        name = validated_data['name']
        base_slug = slugify(name)
        slug = base_slug
        counter = 1
        while Organization.objects.filter(slug=slug).exists():
            slug = f'{base_slug}-{counter}'
            counter += 1
        validated_data['slug'] = slug
        validated_data['owner'] = self.context['request'].user
        return super().create(validated_data)


class MembershipSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    organization_name = serializers.ReadOnlyField(source='organization.name')

    class Meta:
        model = Membership
        fields = ('id', 'user', 'organization_name', 'role', 'is_active', 'joined_at')
        read_only_fields = ('id', 'user', 'organization_name', 'joined_at')


class UpdateRoleSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=Membership.ROLE_CHOICES)


class InvitationSerializer(serializers.ModelSerializer):
    invited_by = UserSerializer(read_only=True)

    class Meta:
        model = Invitation
        fields = ('id', 'email', 'role', 'status', 'invited_by', 'expires_at', 'created_at')
        read_only_fields = ('id', 'status', 'invited_by', 'expires_at', 'created_at')


class SendInvitationSerializer(serializers.Serializer):
    email = serializers.EmailField()
    role  = serializers.ChoiceField(choices=Membership.ROLE_CHOICES, default='member')

    def validate_email(self, value):
        org = self.context['organization']
        if Membership.objects.filter(
            user__email=value, organization=org, is_active=True
        ).exists():
            raise serializers.ValidationError('This user is already a member of the organization.')
        if Invitation.objects.filter(
            email=value, organization=org, status='pending'
        ).exists():
            raise serializers.ValidationError('A pending invitation already exists for this email.')
        return value
