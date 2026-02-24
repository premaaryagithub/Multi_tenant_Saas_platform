from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from apps.organizations.models import Organization, Membership
from apps.projects.models import Project
from apps.tasks.models import Task


class TaskApiTests(APITestCase):
    def setUp(self):
        User = get_user_model()

        self.owner = User.objects.create_user(email='owner@test.com', password='pw12345')
        self.manager = User.objects.create_user(email='manager@test.com', password='pw12345')
        self.member = User.objects.create_user(email='member@test.com', password='pw12345')
        self.outsider = User.objects.create_user(email='outsider@test.com', password='pw12345')

        self.org = Organization.objects.create(name='Org1', slug='org1', owner=self.owner)
        Membership.objects.create(user=self.owner, organization=self.org, role='owner')
        Membership.objects.create(user=self.manager, organization=self.org, role='manager')
        Membership.objects.create(user=self.member, organization=self.org, role='member')

        self.other_org = Organization.objects.create(name='Org2', slug='org2', owner=self.outsider)
        Membership.objects.create(user=self.outsider, organization=self.other_org, role='owner')

        self.project = Project.objects.create(organization=self.org, name='P1', created_by=self.owner)
        self.other_project = Project.objects.create(organization=self.other_org, name='P2', created_by=self.outsider)

        self.task = Task.objects.create(
            project=self.project,
            title='T1',
            created_by=self.owner,
            assignee=self.member,
            status='todo',
            priority='medium',
        )

    def test_manager_can_create_task_in_org_project(self):
        self.client.force_authenticate(user=self.manager)
        resp = self.client.post(
            '/api/v1/tasks/',
            {
                'project_id': str(self.project.id),
                'title': 'New Task',
                'description': 'Hello',
                'assignee_id': str(self.member.id),
                'priority': 'low',
                'status': 'todo',
            },
            format='json',
        )
        self.assertEqual(resp.status_code, 201)

    def test_member_cannot_create_task(self):
        self.client.force_authenticate(user=self.member)
        resp = self.client.post(
            '/api/v1/tasks/',
            {'project_id': str(self.project.id), 'title': 'Nope'},
            format='json',
        )
        self.assertEqual(resp.status_code, 403)

    def test_cross_tenant_project_is_rejected(self):
        self.client.force_authenticate(user=self.manager)
        resp = self.client.post(
            '/api/v1/tasks/',
            {'project_id': str(self.other_project.id), 'title': 'Nope'},
            format='json',
        )
        self.assertEqual(resp.status_code, 400)
        self.assertIn('project_id', resp.data)

    def test_member_can_update_assigned_task(self):
        self.client.force_authenticate(user=self.member)
        resp = self.client.patch(
            f'/api/v1/tasks/{self.task.id}/',
            {'status': 'in_progress'},
            format='json',
        )
        self.assertEqual(resp.status_code, 200)

    def test_member_cannot_update_unassigned_task(self):
        self.task.assignee = None
        self.task.save(update_fields=['assignee'])

        self.client.force_authenticate(user=self.member)
        resp = self.client.patch(
            f'/api/v1/tasks/{self.task.id}/',
            {'status': 'in_progress'},
            format='json',
        )
        self.assertEqual(resp.status_code, 403)
