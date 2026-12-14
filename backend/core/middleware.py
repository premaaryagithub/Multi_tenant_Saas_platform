"""
TenantMiddleware: injects the current organization (tenant) onto request
based on the authenticated user's membership.

All downstream views can access request.org to scope queries.
"""
import uuid

from django.utils.functional import SimpleLazyObject


def parse_uuid(value):
    """Return value as a UUID, or None if it is not a valid UUID."""
    try:
        return uuid.UUID(str(value))
    except (TypeError, ValueError, AttributeError):
        return None


def get_current_org(request):
    """
    Lazily resolve the organization for the authenticated user.
    Returns None for anonymous requests.
    """
    if not hasattr(request, '_cached_org'):
        from apps.organizations.models import Membership
        user = request.user
        if user and user.is_authenticated:
            requested = (
                request.headers.get('X-Org-Id')
                or getattr(request, '_org_id_override', None)
            )
            org_id = parse_uuid(requested) if requested else None
            if requested and org_id is None:
                # Malformed org id: no tenant (403 downstream), not a server error.
                request._cached_org = None
            elif org_id:
                membership = (
                    Membership.objects
                    .select_related('organization')
                    .filter(user=user, organization_id=org_id, is_active=True)
                    .first()
                )
                request._cached_org = membership.organization if membership else None
            else:
                # Fall back to the user's primary (most recent) membership
                membership = (
                    Membership.objects
                    .select_related('organization')
                    .filter(user=user, is_active=True)
                    .order_by('-joined_at')
                    .first()
                )
                request._cached_org = membership.organization if membership else None
        else:
            request._cached_org = None
    return request._cached_org


class TenantMiddleware:
    """
    Middleware that attaches the current tenant (Organization) to every request.

    Usage in views:
        org = request.org          # current tenant
        qs = MyModel.objects.filter(organization=request.org)
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.org = SimpleLazyObject(lambda: get_current_org(request))
        response = self.get_response(request)
        return response
