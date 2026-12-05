import hmac
import os
import secrets
from datetime import datetime

import psycopg2
import click
from flask import Flask, abort, flash, redirect, render_template, request, session, url_for
from werkzeug.security import generate_password_hash

from config import Config
from database.db import dict_cursor, get_db
from routes.allocations import allocations_bp
from routes.auth import auth_bp
from routes.exams import exams_bp
from routes.registrations import registrations_bp
from routes.rooms import rooms_bp
from routes.students import students_bp


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    if not app.config["SECRET_KEY"]:
        app.logger.warning("SECRET_KEY is not set; create one and add it to .env before deployment.")

    app.register_blueprint(auth_bp)
    app.register_blueprint(students_bp)
    app.register_blueprint(exams_bp)
    app.register_blueprint(rooms_bp)
    app.register_blueprint(registrations_bp)
    app.register_blueprint(allocations_bp)

    @app.before_request
    def protect_admin_pages():
        if request.endpoint == "static":
            return
        if request.method == "POST":
            expected = session.get("_csrf_token")
            supplied = request.form.get("_csrf_token", "")
            if not expected or not hmac.compare_digest(expected, supplied):
                abort(400, description="Form expired. Refresh the page and submit it again.")
        if request.endpoint not in {"auth.login", "health"} and not session.get("admin_id"):
            return redirect(url_for("auth.login", next=request.full_path))

    @app.context_processor
    def template_helpers():
        def csrf_token():
            if "_csrf_token" not in session:
                session["_csrf_token"] = secrets.token_urlsafe(32)
            return session["_csrf_token"]
        return {"csrf_token": csrf_token, "now_year": datetime.now().year}

    @app.get("/")
    def index():
        if not session.get("admin_id"):
            return redirect(url_for("auth.login"))
        return redirect(url_for("dashboard"))

    @app.get("/dashboard")
    def dashboard():
        try:
            with get_db() as connection:
                cursor = dict_cursor(connection)
                stats = {}
                for key, table in (
                    ("students", "students"), ("exams", "exams"), ("rooms", "rooms"),
                    ("registrations", "registrations"), ("allocations", "allocations"),
                ):
                    cursor.execute(f"SELECT COUNT(*) AS count FROM {table}")
                    stats[key] = cursor.fetchone()["count"]
                cursor.execute(
                    "SELECT subject_code, subject_name, exam_date, exam_time FROM exams "
                    "WHERE exam_date >= CURRENT_DATE ORDER BY exam_date, exam_time LIMIT 5"
                )
                upcoming_exams = cursor.fetchall()
                cursor.execute(
                    "SELECT COUNT(*) AS count FROM registrations r WHERE NOT EXISTS "
                    "(SELECT 1 FROM allocations a WHERE a.registration_id=r.registration_id)"
                )
                stats["unallocated"] = cursor.fetchone()["count"]
        except (psycopg2.Error, RuntimeError):
            app.logger.exception("Unable to load dashboard data")
            stats = {"students": 0, "exams": 0, "rooms": 0, "registrations": 0, "allocations": 0, "unallocated": 0}
            upcoming_exams = []
            flash("Dashboard data could not be loaded. Check your database connection.", "error")
        return render_template("dashboard.html", stats=stats, upcoming_exams=upcoming_exams)

    @app.get("/health")
    def health():
        try:
            with get_db() as connection:
                cursor = connection.cursor()
                cursor.execute("SELECT 1")
            return {"status": "ok", "database": "connected"}
        except (psycopg2.Error, RuntimeError):
            app.logger.exception("Database health check failed")
            return {"status": "error", "database": "unavailable"}, 503

    @app.cli.command("create-admin")
    @click.option("--username", prompt=True)
    def create_admin(username):
        """Create an admin using a securely hashed password."""
        username = username.strip()
        if not username:
            raise click.ClickException("Username cannot be empty.")

        try:
            with get_db() as connection:
                cursor = dict_cursor(connection)
                cursor.execute("SELECT admin_id FROM admin WHERE username = %s", (username,))
                if cursor.fetchone():
                    raise click.ClickException("That username already exists.")
        except click.ClickException:
            raise
        except (psycopg2.Error, RuntimeError) as error:
            raise click.ClickException(f"Could not check the admin username: {error}") from error

        password = click.prompt("Password", hide_input=True, confirmation_prompt=True)
        if len(password) < 12:
            raise click.ClickException("Use a password with at least 12 characters.")
        try:
            with get_db() as connection:
                cursor = dict_cursor(connection)
                cursor.execute(
                    "INSERT INTO admin (username, password_hash) VALUES (%s, %s)",
                    (username.strip(), generate_password_hash(password)),
                )
        except psycopg2.IntegrityError as error:
            raise click.ClickException("That username already exists or violates an admin constraint.") from error
        except (psycopg2.Error, RuntimeError) as error:
            raise click.ClickException(f"Admin could not be created: {error}") from error
        click.echo("Admin account created.")

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG", "false").lower() == "true")
