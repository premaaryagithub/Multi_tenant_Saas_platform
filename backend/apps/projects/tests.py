from django.contrib.auth import get_user_model
from django.db import connection
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APITestCase

from apps.organizations.models import Membership, Organization
from apps.projects.models import Project, ProjectMember
from apps.tasks.models import Task


class ProjectApiTests(APITestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(email='owner@test.com', password='pw12345')
        self.manager = User.objects.create_user(email='manager@test.com', password='pw12345')
        self.member = User.objects.create_user(email='member@test.com', password='pw12345')
        self.outsider = User.objects.create_user(email='outsider@test.com', password='pw12345')

        self.org = Organization.objects.create(name='Org', slug='org', owner=self.owner)
        for user, role in [(self.owner, 'owner'), (self.manager, 'manager'), (self.member, 'member')]:
            Membership.objects.create(user=user, organization=self.org, role=role)
        other = Organization.objects.create(name='Other', slug='other', owner=self.outsider)
        Membership.objects.create(user=self.outsider, organization=other, role='owner')

        self.project = Project.objects.create(organization=self.org, name='P1', created_by=self.owner)

    def as_user(self, user):
        self.client.force_authenticate(user)
        self.client.credentials(HTTP_X_ORG_ID=str(self.org.id))

    def test_member_cannot_update_project(self):
        self.as_user(self.member)
        resp = self.client.patch(f'/api/v1/projects/{self.project.id}/', {'name': 'Renamed'}, format='json')
        self.assertEqual(resp.status_code, 403)

    def test_member_cannot_delete_project(self):
        self.as_user(self.member)
        resp = self.client.delete(f'/api/v1/projects/{self.project.id}/')
        self.assertEqual(resp.status_code, 403)
        self.assertTrue(Project.objects.filter(id=self.project.id).exists())

    def test_manager_can_update_project(self):
        self.as_user(self.manager)
        resp = self.client.patch(f'/api/v1/projects/{self.project.id}/', {'name': 'Renamed'}, format='json')
        self.assertEqual(resp.status_code, 200)

    def test_member_can_still_view_projects(self):
        self.as_user(self.member)
        self.assertEqual(self.client.get('/api/v1/projects/').status_code, 200)
        self.assertEqual(self.client.get(f'/api/v1/projects/{self.project.id}/').status_code, 200)

    def test_cannot_add_user_from_another_org_to_project(self):
        self.as_user(self.manager)
        resp = self.client.post(
            f'/api/v1/projects/{self.project.id}/add_member/', {'user_id': str(self.outsider.id)}, format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertFalse(ProjectMember.objects.filter(project=self.project, user=self.outsider).exists())

    def test_add_member_rejects_unknown_role(self):
        self.as_user(self.manager)
        resp = self.client.post(
            f'/api/v1/projects/{self.project.id}/add_member/',
            {'user_id': str(self.member.id), 'role': 'superuser'}, format='json')
        self.assertEqual(resp.status_code, 400)

    def test_add_org_member_to_project(self):
        self.as_user(self.manager)
        resp = self.client.post(
            f'/api/v1/projects/{self.project.id}/add_member/', {'user_id': str(self.member.id)}, format='json')
        self.assertEqual(resp.status_code, 201)

    def _list_query_count(self):
        with CaptureQueriesContext(connection) as ctx:
            resp = self.client.get('/api/v1/projects/')
        self.assertEqual(resp.status_code, 200)
        return len(ctx.captured_queries)

    def test_project_list_query_count_does_not_grow_with_projects(self):
        self.as_user(self.member)
        Task.objects.create(project=self.project, title='t', created_by=self.owner, status='done')
        one = self._list_query_count()
        for i in range(10):
            p = Project.objects.create(organization=self.org, name=f'P{i}', created_by=self.owner)
            Task.objects.create(project=p, title='t', created_by=self.owner)
        self.assertEqual(self._list_query_count(), one)

    def test_task_counts_and_completion_rate_are_correct(self):
        self.as_user(self.member)
        Task.objects.create(project=self.project, title='a', created_by=self.owner, status='done')
        Task.objects.create(project=self.project, title='b', created_by=self.owner, status='todo')
        listed = self.client.get('/api/v1/projects/').data['results'][0]
        self.assertEqual(listed['task_count'], 2)
        detail = self.client.get(f'/api/v1/projects/{self.project.id}/').data
        self.assertEqual((detail['task_count'], detail['completion_rate']), (2, 50.0))
