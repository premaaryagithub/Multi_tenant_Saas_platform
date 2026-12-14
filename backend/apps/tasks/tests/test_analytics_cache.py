from django.contrib.auth import get_user_model
from django.core.cache import cache
from rest_framework.test import APITestCase

from apps.organizations.models import Membership, Organization
from apps.projects.models import Project
from apps.tasks.models import Task


class AnalyticsCacheTests(APITestCase):
    def setUp(self):
        cache.clear()
        User = get_user_model()
        self.owner = User.objects.create_user(email='owner@test.com', password='pw12345')
        self.org = Organization.objects.create(name='Org', slug='org', owner=self.owner)
        Membership.objects.create(user=self.owner, organization=self.org, role='owner')
        self.project = Project.objects.create(organization=self.org, name='P1', created_by=self.owner)
        self.task = Task.objects.create(project=self.project, title='T', created_by=self.owner, status='todo')
        self.client.force_authenticate(self.owner)
        self.client.credentials(HTTP_X_ORG_ID=str(self.org.id))

    def analytics(self):
        resp = self.client.get('/api/v1/tasks/analytics/')
        self.assertEqual(resp.status_code, 200)
        return resp.data

    def test_analytics_are_cached(self):
        self.analytics()
        with self.assertNumQueries(2):  # membership lookups only, no task queries
            self.analytics()

    def test_completing_a_task_refreshes_analytics(self):
        self.assertEqual(self.analytics()['completion_percentage'], 0)
        with self.captureOnCommitCallbacks(execute=True):
            resp = self.client.patch(f'/api/v1/tasks/{self.task.id}/move/', {'status': 'done'}, format='json')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(self.analytics()['completion_percentage'], 100.0)

    def test_new_task_refreshes_analytics(self):
        self.analytics()
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post('/api/v1/tasks/', {'project_id': str(self.project.id), 'title': 'T2'}, format='json')
        self.assertEqual(self.analytics()['tasks_per_project'][0]['count'], 2)

    def test_deleting_a_task_refreshes_analytics(self):
        self.analytics()
        with self.captureOnCommitCallbacks(execute=True):
            self.client.delete(f'/api/v1/tasks/{self.task.id}/')
        self.assertEqual(self.analytics()['tasks_per_project'], [])
