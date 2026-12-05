import unittest
from contextlib import nullcontext
from unittest.mock import MagicMock, patch

import app as app_module
from werkzeug.security import check_password_hash, generate_password_hash


class CreateAdminCommandTests(unittest.TestCase):
    def setUp(self):
        self.app = app_module.create_app()
        self.runner = self.app.test_cli_runner()
        self.cursor = MagicMock()
        self.connection = object()

    def invoke_with_database(self, input_text, existing_admin=None):
        self.cursor.fetchone.return_value = existing_admin
        with (
            patch.object(app_module, "get_db", return_value=nullcontext(self.connection)) as get_db,
            patch.object(app_module, "dict_cursor", return_value=self.cursor),
        ):
            result = self.runner.invoke(
                self.app,
                ["create-admin", "--username", "  coordinator  "],
                input=input_text,
            )
        return result, get_db

    def test_creates_admin_with_hashed_password(self):
        result, get_db = self.invoke_with_database(
            "correct-horse-battery\ncorrect-horse-battery\n"
        )

        self.assertEqual(result.exit_code, 0, result.output)
        statements = [call.args[0] for call in self.cursor.execute.call_args_list]
        self.assertIn("SELECT admin_id FROM admin WHERE username = %s", statements[0])
        self.assertEqual(statements[1], "INSERT INTO admin (username, password_hash) VALUES (%s, %s)")
        insert_params = self.cursor.execute.call_args_list[1].args[1]
        self.assertEqual(insert_params[0], "coordinator")
        self.assertNotEqual(insert_params[1], "correct-horse-battery")
        self.assertTrue(check_password_hash(insert_params[1], "correct-horse-battery"))
        self.assertEqual(get_db.call_count, 2)

    def test_existing_username_is_rejected_before_password_prompt_or_insert(self):
        result, _ = self.invoke_with_database("", existing_admin={"admin_id": 7})

        self.assertNotEqual(result.exit_code, 0)
        self.assertIn("That username already exists.", result.output)
        self.cursor.execute.assert_called_once_with(
            "SELECT admin_id FROM admin WHERE username = %s", ("coordinator",)
        )

    def test_short_password_is_rejected_without_insert(self):
        result, _ = self.invoke_with_database("short-password\nshort-password\n")

        self.assertNotEqual(result.exit_code, 0)
        self.assertIn("at least 12 characters", result.output)
        self.assertEqual(self.cursor.execute.call_count, 1)


class AdminLoginTests(unittest.TestCase):
    def test_login_verifies_password_hash(self):
        flask_app = app_module.create_app()
        client = flask_app.test_client()
        client.get("/login")
        with client.session_transaction() as session:
            csrf_token = session["_csrf_token"]

        cursor = MagicMock()
        cursor.fetchone.return_value = {
            "admin_id": 5,
            "username": "coordinator",
            "password_hash": generate_password_hash("correct-horse-battery"),
        }
        with (
            patch("routes.auth.get_db", return_value=nullcontext(object())),
            patch("routes.auth.dict_cursor", return_value=cursor),
        ):
            response = client.post(
                "/login",
                data={
                    "_csrf_token": csrf_token,
                    "username": "coordinator",
                    "password": "correct-horse-battery",
                },
            )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/dashboard"))

    def test_login_rejects_wrong_password(self):
        flask_app = app_module.create_app()
        client = flask_app.test_client()
        client.get("/login")
        with client.session_transaction() as session:
            csrf_token = session["_csrf_token"]

        cursor = MagicMock()
        cursor.fetchone.return_value = {
            "admin_id": 5,
            "username": "coordinator",
            "password_hash": generate_password_hash("correct-horse-battery"),
        }
        with (
            patch("routes.auth.get_db", return_value=nullcontext(object())),
            patch("routes.auth.dict_cursor", return_value=cursor),
        ):
            response = client.post(
                "/login",
                data={
                    "_csrf_token": csrf_token,
                    "username": "coordinator",
                    "password": "wrong-password",
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"The username or password was not recognized.", response.data)


if __name__ == "__main__":
    unittest.main()
