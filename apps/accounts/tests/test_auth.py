from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

User = get_user_model()
PUBKEY = "0279be667ef9dcbbac55a06295ce870b07029bfcdb2dce28d959f2815b16f81798"


class AuthTests(APITestCase):
    def register(self, **kw):
        data = {"username": "alice", "email": "alice@example.com", "password": "Correct-horse-9", **kw}
        return self.client.post("/api/auth/register/", data, format="json")

    def test_register_login_profile_logout(self):
        r = self.register()
        self.assertEqual(r.status_code, 201)
        self.assertNotIn("password", r.json()["user"])
        user = User.objects.get(username="alice")
        self.assertNotEqual(user.password, "Correct-horse-9")  # stored hashed
        login = self.client.post("/api/auth/login/", {"username": "alice", "password": "Correct-horse-9"}, format="json")
        self.assertEqual(login.status_code, 200)
        self.client.credentials(HTTP_AUTHORIZATION="Bearer " + login.json()["access"])
        self.assertEqual(self.client.get("/api/auth/profile/").json()["email"], "alice@example.com")
        out = self.client.post("/api/auth/logout/", {"refresh": login.json()["refresh"]}, format="json")
        self.assertEqual(out.status_code, 204)
        again = self.client.post("/api/auth/refresh/", {"refresh": login.json()["refresh"]}, format="json")
        self.assertEqual(again.status_code, 401)  # blacklisted

    def test_weak_password_and_duplicate_email_rejected(self):
        self.assertEqual(self.register(password="123").status_code, 400)
        self.assertEqual(self.register().status_code, 201)
        self.assertEqual(self.register(username="bob").status_code, 400)

    def test_protected_endpoints_require_auth(self):
        for path in ("/api/auth/profile/", "/api/switches/", "/api/contracts/", "/api/transactions/", "/api/claims/"):
            self.assertEqual(self.client.get(path).status_code, 401, path)

    def test_owner_pubkey_validation(self):
        self.assertEqual(self.register(owner_pubkey="zz").status_code, 400)
        self.assertEqual(self.register(owner_pubkey=PUBKEY).status_code, 201)
