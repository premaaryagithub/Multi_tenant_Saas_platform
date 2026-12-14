from django.contrib.auth import get_user_model
from django.core import mail
from rest_framework.test import APITestCase

from apps.organizations.models import Invitation, Membership, Organization


class OrgTestBase(APITestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(email='owner@test.com', password='pw12345')
        self.admin = User.objects.create_user(email='admin@test.com', password='pw12345')
        self.member = User.objects.create_user(email='member@test.com', password='pw12345')

        self.org = Organization.objects.create(name='Org B', slug='org-b', owner=self.owner)
        Membership.objects.create(user=self.owner, organization=self.org, role='owner')
        Membership.objects.create(user=self.admin, organization=self.org, role='admin')
        Membership.objects.create(user=self.member, organization=self.org, role='member')

        # The plain member also owns a second organization of their own.
        self.own_org = Organization.objects.create(name='Org A', slug='org-a', owner=self.member)
        Membership.objects.create(user=self.member, organization=self.own_org, role='owner')

    def as_user(self, user, org=None):
        self.client.force_authenticate(user)
        self.client.credentials(**({'HTTP_X_ORG_ID': str(org.id)} if org else {}))


class CrossTenantRoleTests(OrgTestBase):
    """Role checks must use the organization in the URL, not the X-Org-Id header."""

    def test_member_cannot_rename_org_using_owner_role_from_other_org(self):
        self.as_user(self.member, org=self.own_org)
        resp = self.client.patch(f'/api/v1/organizations/{self.org.id}/', {'name': 'Hacked'}, format='json')
        self.assertEqual(resp.status_code, 403)
        self.org.refresh_from_db()
        self.assertEqual(self.org.name, 'Org B')

    def test_member_cannot_delete_org_using_owner_role_from_other_org(self):
        self.as_user(self.member, org=self.own_org)
        resp = self.client.delete(f'/api/v1/organizations/{self.org.id}/')
        self.assertEqual(resp.status_code, 403)
        self.assertTrue(Organization.objects.filter(id=self.org.id).exists())

    def test_member_cannot_promote_self_using_owner_role_from_other_org(self):
        self.as_user(self.member, org=self.own_org)
        resp = self.client.patch(
            f'/api/v1/organizations/{self.org.id}/members/{self.member.id}/role/',
            {'role': 'admin'}, format='json')
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(Membership.objects.get(user=self.member, organization=self.org).role, 'member')

    def test_member_cannot_invite_using_owner_role_from_other_org(self):
        self.as_user(self.member)  # no header: falls back to most recent membership (Org A)
        resp = self.client.post(
            f'/api/v1/organizations/{self.org.id}/invite/',
            {'email': 'friend@test.com', 'role': 'admin'}, format='json')
        self.assertEqual(resp.status_code, 403)
        self.assertFalse(Invitation.objects.filter(organization=self.org).exists())

    def test_owner_can_still_manage_own_org(self):
        self.as_user(self.owner, org=self.org)
        resp = self.client.patch(f'/api/v1/organizations/{self.org.id}/', {'name': 'Org B2'}, format='json')
        self.assertEqual(resp.status_code, 200)


class RoleEscalationTests(OrgTestBase):
    def test_admin_cannot_invite_an_owner(self):
        self.as_user(self.admin, org=self.org)
        resp = self.client.post(
            f'/api/v1/organizations/{self.org.id}/invite/',
            {'email': 'x@test.com', 'role': 'owner'}, format='json')
        self.assertEqual(resp.status_code, 400)

    def test_admin_cannot_grant_owner_role(self):
        self.as_user(self.admin, org=self.org)
        resp = self.client.patch(
            f'/api/v1/organizations/{self.org.id}/members/{self.member.id}/role/',
            {'role': 'owner'}, format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(Membership.objects.get(user=self.member, organization=self.org).role, 'member')

    def test_admin_can_promote_member_to_manager(self):
        self.as_user(self.admin, org=self.org)
        resp = self.client.patch(
            f'/api/v1/organizations/{self.org.id}/members/{self.member.id}/role/',
            {'role': 'manager'}, format='json')
        self.assertEqual(resp.status_code, 200)

    def test_invite_and_role_change_still_work_for_owner(self):
        self.as_user(self.owner, org=self.org)
        with self.captureOnCommitCallbacks(execute=True):
            resp = self.client.post(
                f'/api/v1/organizations/{self.org.id}/invite/',
                {'email': 'new@test.com', 'role': 'admin'}, format='json')
        self.assertEqual(resp.status_code, 201)
        # The Celery task sends the email once the invitation is committed.
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['new@test.com'])

    def test_manager_cannot_remove_an_admin(self):
        manager = get_user_model().objects.create_user(email='m2@test.com', password='pw12345')
        Membership.objects.create(user=manager, organization=self.org, role='manager')
        self.as_user(manager, org=self.org)
        # Manager is below Admin role required for this endpoint
        resp = self.client.delete(f'/api/v1/organizations/{self.org.id}/members/{self.admin.id}/')
        self.assertEqual(resp.status_code, 403)


class InvitationAcceptTests(OrgTestBase):
    def test_reinvited_user_gets_the_invited_role_not_their_old_one(self):
        Membership.objects.filter(user=self.admin, organization=self.org).update(is_active=False)
        invite = Invitation.objects.create(
            organization=self.org, invited_by=self.owner, email='admin@test.com', role='member')
        self.as_user(self.admin)
        resp = self.client.post(f'/api/v1/organizations/invitations/{invite.token}/accept/')
        self.assertEqual(resp.status_code, 200)
        m = Membership.objects.get(user=self.admin, organization=self.org)
        self.assertEqual((m.is_active, m.role), (True, 'member'))

    def test_invite_email_match_ignores_case(self):
        invite = Invitation.objects.create(
            organization=self.org, invited_by=self.owner, email='New.User@Test.com', role='member')
        newbie = get_user_model().objects.create_user(email='new.user@test.com', password='pw12345')
        self.as_user(newbie)
        resp = self.client.post(f'/api/v1/organizations/invitations/{invite.token}/accept/')
        self.assertEqual(resp.status_code, 200)


class TenantHeaderTests(OrgTestBase):
    def test_malformed_org_header_is_not_a_server_error(self):
        self.client.force_authenticate(self.member)
        self.client.credentials(HTTP_X_ORG_ID='not-a-uuid')
        resp = self.client.get('/api/v1/projects/')
        self.assertLess(resp.status_code, 500)

    def test_header_for_org_user_does_not_belong_to_gives_no_access(self):
        self.as_user(self.admin, org=self.own_org)
        resp = self.client.get('/api/v1/projects/')
        self.assertEqual(resp.status_code, 403)
