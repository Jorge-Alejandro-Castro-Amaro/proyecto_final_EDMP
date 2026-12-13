import re
import unittest
from unittest.mock import patch

from server import app


class CsrfProtectionTests(unittest.TestCase):
    def setUp(self) -> None:
        app.config["TESTING"] = True
        self.client = app.test_client()

    def test_login_post_requires_csrf_token(self) -> None:
        response = self.client.post(
            "/login",
            data={"nickname": "admin", "password": "incorrect"},
        )
        self.assertEqual(response.status_code, 400)

        page = self.client.get("/login").get_data(as_text=True)
        match = re.search(r'name="_csrf_token" value="([^"]+)"', page)
        self.assertIsNotNone(match)
        token = match.group(1)

        with patch("server.UsuarioDAO.validar", return_value=None):
            response = self.client.post(
                "/login",
                data={
                    "nickname": "admin",
                    "password": "incorrect",
                    "_csrf_token": token,
                },
            )
        self.assertEqual(response.status_code, 200)

    def test_logout_is_post_only_and_requires_csrf_token(self) -> None:
        self.assertEqual(self.client.get("/logout").status_code, 405)

        with self.client.session_transaction() as session:
            session["nickname"] = "admin"
            session["_csrf_token"] = "test-token"

        self.assertEqual(self.client.post("/logout").status_code, 400)
        response = self.client.post(
            "/logout",
            data={"_csrf_token": "test-token"},
        )
        self.assertEqual(response.status_code, 302)
        with self.client.session_transaction() as session:
            self.assertNotIn("nickname", session)

    def test_product_creation_requires_csrf_token_before_processing(self) -> None:
        with self.client.session_transaction() as session:
            session["nickname"] = "admin"
            session["_csrf_token"] = "test-token"

        data = {
            "clave": "",
            "descripcion": "",
            "unidad": "",
            "precio": "",
            "existencia": "",
        }
        self.assertEqual(
            self.client.post("/productos/nuevo", data=data).status_code,
            400,
        )

        response = self.client.post(
            "/productos/nuevo",
            data={**data, "_csrf_token": "test-token"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("Todos los campos son obligatorios.", response.get_data(as_text=True))
