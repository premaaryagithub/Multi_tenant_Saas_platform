"""
Celery tasks for the organizations app.
Currently handles async email sending for org invitations.
"""
from celery import shared_task
from django.core.mail import send_mail
from django.conf import settings
import logging

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def send_invitation_email(self, invitation_id: str):
    """
    Send an invitation email to a prospective org member.
    Retries up to 3 times with 60s delay on failure.
    """
    from apps.organizations.models import Invitation
    try:
        invitation = Invitation.objects.select_related('organization', 'invited_by').get(id=invitation_id)
    except Invitation.DoesNotExist:
        logger.error(f'Invitation {invitation_id} not found; skipping email.')
        return

    invite_url = f"{settings.FRONTEND_URL}/invite/accept/{invitation.token}/"
    org_name   = invitation.organization.name
    inviter    = invitation.invited_by.full_name if invitation.invited_by else 'A team member'

    subject = f"You're invited to join {org_name} on SaaS Platform"
    message = f"""
Hi there!

{inviter} has invited you to join the organization "{org_name}" as a {invitation.role}.

Click the link below to accept your invitation (valid for 7 days):
{invite_url}

If you don't have an account yet, you'll be prompted to register first.

Best,
The SaaS Platform Team
    """.strip()

    try:
        send_mail(
            subject=subject,
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[invitation.email],
            fail_silently=False,
        )
        logger.info(f'Invitation email sent to {invitation.email} for org {org_name}')
    except Exception as exc:
        logger.error(f'Failed to send invitation email to {invitation.email}: {exc}')
        raise self.retry(exc=exc)
