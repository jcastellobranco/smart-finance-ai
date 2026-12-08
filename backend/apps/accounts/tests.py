import base64

from django.contrib.auth import get_user_model
from django.core.cache import cache
from rest_framework import status
from rest_framework.test import APITestCase

User = get_user_model()


class AuthenticationHardeningTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user("alice", password="pass12345")

    def test_basic_authentication_is_not_accepted(self):
        credentials = base64.b64encode(b"alice:pass12345").decode()
        response = self.client.get(
            "/api/accounts/me/", HTTP_AUTHORIZATION=f"Basic {credentials}"
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_token_authentication_still_works(self):
        login = self.client.post(
            "/api/accounts/login/",
            {"username": "alice", "password": "pass12345"},
            format="json",
        )
        self.assertEqual(login.status_code, status.HTTP_200_OK)
        response = self.client.get(
            "/api/accounts/me/", HTTP_AUTHORIZATION=f"Token {login.data['token']}"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_login_is_rate_limited(self):
        statuses = [
            self.client.post(
                "/api/accounts/login/",
                {"username": "alice", "password": "wrong-password"},
                format="json",
            ).status_code
            for _ in range(11)
        ]
        self.assertEqual(statuses[:10], [status.HTTP_400_BAD_REQUEST] * 10)
        self.assertEqual(statuses[10], status.HTTP_429_TOO_MANY_REQUESTS)

    def test_register_is_rate_limited(self):
        statuses = [
            self.client.post(
                "/api/accounts/register/", {"username": ""}, format="json"
            ).status_code
            for _ in range(11)
        ]
        self.assertEqual(statuses[10], status.HTTP_429_TOO_MANY_REQUESTS)
