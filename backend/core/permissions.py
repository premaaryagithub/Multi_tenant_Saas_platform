"""
RBAC Permission Classes for the Multi-Tenant SaaS Platform.

Permission matrix:
  Owner   - Full access to everything in the org
  Admin   - Manage users + projects
  Manager - Create projects, assign tasks
  Member  - View and update assigned tasks only
"""
from rest_framework.permissions import BasePermission
from apps.organizations.models import Membership


class RoleChoices:
    OWNER = 'owner'
    ADMIN = 'admin'
    MANAGER = 'manager'
    MEMBER = 'member'

    HIERARCHY = {
        OWNER: 4,
        ADMIN: 3,
        MANAGER: 2,
        MEMBER: 1,
    }

    @classmethod
    def gte(cls, user_role, required_role):
        """Return True if user_role >= required_role in hierarchy."""
        return cls.HIERARCHY.get(user_role, 0) >= cls.HIERARCHY.get(required_role, 0)


def get_user_membership(request):
    """Get authenticated user's Membership in the current org (cached on request)."""
    if not hasattr(request, '_cached_membership'):
        org = getattr(request, 'org', None)
        if org and request.user.is_authenticated:
            try:
                request._cached_membership = Membership.objects.get(
                    user=request.user,
                    organization=org,
                    is_active=True
                )
            except Membership.DoesNotExist:
                request._cached_membership = None
        else:
            request._cached_membership = None
    return request._cached_membership


class IsOrgMember(BasePermission):
    """Allows any active member of the current organization."""
    message = 'You are not a member of this organization.'

    def has_permission(self, request, view):
        return get_user_membership(request) is not None


class IsOrgManager(BasePermission):
    """Requires Manager role or higher."""
    message = 'Manager or higher role required.'

    def has_permission(self, request, view):
        m = get_user_membership(request)
        return m is not None and RoleChoices.gte(m.role, RoleChoices.MANAGER)


class IsOrgAdmin(BasePermission):
    """Requires Admin role or higher."""
    message = 'Admin or higher role required.'

    def has_permission(self, request, view):
        m = get_user_membership(request)
        return m is not None and RoleChoices.gte(m.role, RoleChoices.ADMIN)


class IsOrgOwner(BasePermission):
    """Requires Owner role."""
    message = 'Owner role required.'

    def has_permission(self, request, view):
        m = get_user_membership(request)
        return m is not None and m.role == RoleChoices.OWNER


class IsOrgAdminOrReadOnly(BasePermission):
    """
    Read access for all org members; write access for Admin+.
    """
    def has_permission(self, request, view):
        m = get_user_membership(request)
        if m is None:
            return False
        if request.method in ('GET', 'HEAD', 'OPTIONS'):
            return True
        return RoleChoices.gte(m.role, RoleChoices.ADMIN)


class IsTaskAssigneeOrAdmin(BasePermission):
    """
    Object-level: allow if user is the task assignee OR Admin+.
    """
    message = 'You must be the task assignee or an admin.'

    def has_object_permission(self, request, view, obj):
        m = get_user_membership(request)
        if m is None:
            return False
        if RoleChoices.gte(m.role, RoleChoices.ADMIN):
            return True
        return obj.assignee == request.user
