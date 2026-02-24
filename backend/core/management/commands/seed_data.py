from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from django.db import transaction

from apps.organizations.models import Organization, Membership
from apps.projects.models import Project, ProjectMember
from apps.tasks.models import Task, SubTask, Comment, ActivityLog


class Command(BaseCommand):
    help = 'Seed sample data for local development/demo.'

    def add_arguments(self, parser):
        parser.add_argument('--reset', action='store_true', help='Delete existing sample data before seeding')

    @transaction.atomic
    def handle(self, *args, **options):
        reset = options.get('reset', False)
        User = get_user_model()

        if reset:
            Comment.objects.all().delete()
            SubTask.objects.all().delete()
            Task.objects.all().delete()
            ProjectMember.objects.all().delete()
            Project.objects.all().delete()
            ActivityLog.objects.all().delete()
            Membership.objects.all().delete()
            Organization.objects.all().delete()
            User.objects.filter(is_superuser=False).delete()

        owner, _ = User.objects.get_or_create(
            email='owner@acme.com',
            defaults={'first_name': 'Olivia', 'last_name': 'Owner'}
        )
        owner.set_password('Password@123')
        owner.save(update_fields=['password'])

        admin, _ = User.objects.get_or_create(
            email='admin@acme.com',
            defaults={'first_name': 'Adam', 'last_name': 'Admin'}
        )
        admin.set_password('Password@123')
        admin.save(update_fields=['password'])

        manager, _ = User.objects.get_or_create(
            email='manager@acme.com',
            defaults={'first_name': 'Maya', 'last_name': 'Manager'}
        )
        manager.set_password('Password@123')
        manager.save(update_fields=['password'])

        member, _ = User.objects.get_or_create(
            email='member@acme.com',
            defaults={'first_name': 'Max', 'last_name': 'Member'}
        )
        member.set_password('Password@123')
        member.save(update_fields=['password'])

        org, _ = Organization.objects.get_or_create(
            slug='acme',
            defaults={'name': 'Acme Inc', 'description': 'Demo organization', 'owner': owner}
        )

        Membership.objects.get_or_create(user=owner, organization=org, defaults={'role': 'owner'})
        Membership.objects.get_or_create(user=admin, organization=org, defaults={'role': 'admin'})
        Membership.objects.get_or_create(user=manager, organization=org, defaults={'role': 'manager'})
        Membership.objects.get_or_create(user=member, organization=org, defaults={'role': 'member'})

        project, _ = Project.objects.get_or_create(
            organization=org,
            name='Platform Revamp',
            defaults={'description': 'Migration + feature work', 'status': 'active', 'created_by': owner}
        )

        ProjectMember.objects.get_or_create(project=project, user=owner, defaults={'role': 'lead'})
        ProjectMember.objects.get_or_create(project=project, user=admin, defaults={'role': 'member'})
        ProjectMember.objects.get_or_create(project=project, user=manager, defaults={'role': 'member'})
        ProjectMember.objects.get_or_create(project=project, user=member, defaults={'role': 'member'})

        t1, _ = Task.objects.get_or_create(
            project=project,
            title='Set up Kanban board',
            defaults={
                'description': 'Add drag-and-drop and status transitions',
                'status': 'in_progress',
                'priority': 'high',
                'assignee': member,
                'created_by': manager,
                'position': 1,
            }
        )
        SubTask.objects.get_or_create(task=t1, title='Implement move endpoint')
        SubTask.objects.get_or_create(task=t1, title='Frontend column rendering')
        Comment.objects.get_or_create(task=t1, author=member, body='Working on DnD wiring now.')

        t2, _ = Task.objects.get_or_create(
            project=project,
            title='Invitation emails',
            defaults={
                'description': 'Send invitation links in background via Celery',
                'status': 'todo',
                'priority': 'medium',
                'assignee': admin,
                'created_by': owner,
                'position': 0,
            }
        )
        Comment.objects.get_or_create(task=t2, author=admin, body='Will verify SMTP settings / console backend.')

        ActivityLog.objects.get_or_create(
            organization=org,
            action='seed.created',
            entity_type='organization',
            entity_id=str(org.id),
            defaults={'entity_name': org.name, 'user': owner, 'metadata': {'project_id': str(project.id)}},
        )

        self.stdout.write(self.style.SUCCESS('Seed data created.'))
        self.stdout.write('Demo users (password: Password@123):')
        self.stdout.write('  owner@acme.com (Owner)')
        self.stdout.write('  admin@acme.com (Admin)')
        self.stdout.write('  manager@acme.com (Manager)')
        self.stdout.write('  member@acme.com (Member)')
