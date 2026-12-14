"""Refresh an organization's cached analytics when its tasks or projects change."""
from django.db import transaction
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from apps.projects.models import Project

from .cache import invalidate_org_analytics
from .models import Task


def _invalidate_after_commit(org_id):
    if org_id:
        transaction.on_commit(lambda: invalidate_org_analytics(org_id))


@receiver(post_save, sender=Task)
@receiver(post_delete, sender=Task)
def task_changed(sender, instance, **kwargs):
    org_id = (
        Project.objects.filter(id=instance.project_id)
        .values_list('organization_id', flat=True)
        .first()
    )
    _invalidate_after_commit(org_id)


@receiver(post_save, sender=Project)
@receiver(post_delete, sender=Project)
def project_changed(sender, instance, **kwargs):
    # Project names and deletions show up in tasks_per_project.
    _invalidate_after_commit(instance.organization_id)
