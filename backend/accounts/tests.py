from rest_framework.test import APITestCase

from accounts.models import User


class RegistrationTests(APITestCase):
    def test_public_registration_cannot_choose_a_role(self):
        response = self.client.post('/api/auth/register/', {
            'username': 'mallory', 'password': 'a-long-password', 'role': 'admin',
        })
        self.assertEqual(response.status_code, 201)
        self.assertEqual(User.objects.get(username='mallory').role, User.Role.PATIENT)
