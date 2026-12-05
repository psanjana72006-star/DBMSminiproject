import psycopg2
from flask import Blueprint, current_app, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

from database.db import dict_cursor, get_db

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if session.get("admin_id"):
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        try:
            with get_db() as connection:
                cursor = dict_cursor(connection)
                cursor.execute(
                    "SELECT admin_id, username, password_hash FROM admin WHERE username = %s",
                    (username,),
                )
                admin = cursor.fetchone()
        except (psycopg2.Error, RuntimeError):
            current_app.logger.exception("Unable to authenticate against the database")
            flash("Login is unavailable. Check your database connection and try again.", "error")
            return render_template("login.html")

        if admin and check_password_hash(admin["password_hash"], password):
            session.clear()
            session["admin_id"] = admin["admin_id"]
            session["admin_username"] = admin["username"]
            return redirect(url_for("dashboard"))
        flash("The username or password was not recognized.", "error")

    return render_template("login.html")


@auth_bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("You have been signed out.", "success")
    return redirect(url_for("auth.login"))
