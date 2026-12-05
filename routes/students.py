import psycopg2
from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from psycopg2 import IntegrityError

from database.db import dict_cursor, get_db

students_bp = Blueprint("students", __name__, url_prefix="/students")


def _values():
    return (
        request.form.get("usn", "").strip().upper(),
        request.form.get("name", "").strip(),
        request.form.get("branch", "").strip().upper(),
        int(request.form.get("semester", "")),
    )


@students_bp.route("/", methods=["GET", "POST"])
def index():
    if request.method == "POST":
        try:
            values = _values()
            if not all(values[:3]) or not 1 <= values[3] <= 12:
                raise ValueError
            with get_db() as connection:
                cursor = dict_cursor(connection)
                cursor.execute(
                    "INSERT INTO students (usn, name, branch, semester) VALUES (%s, %s, %s, %s)",
                    values,
                )
        except ValueError:
            flash("Enter a USN, name, branch, and semester from 1 to 12.", "error")
        except IntegrityError:
            flash("That USN already exists or the student could not be saved.", "error")
        except (psycopg2.Error, RuntimeError):
            current_app.logger.exception("Unable to create student")
            flash("The student could not be saved. Check the database and try again.", "error")
        else:
            flash("Student added successfully.", "success")
        return redirect(url_for("students.index"))

    try:
        with get_db() as connection:
            cursor = dict_cursor(connection)
            cursor.execute(
                "SELECT student_id, usn, name, branch, semester FROM students ORDER BY name"
            )
            students = cursor.fetchall()
    except (psycopg2.Error, RuntimeError):
        current_app.logger.exception("Unable to load students")
        students = []
        flash("Students could not be loaded. Check your database connection.", "error")
    return render_template("students.html", students=students)


@students_bp.route("/<int:student_id>/edit", methods=["POST"])
def edit(student_id):
    try:
        values = _values()
        if not all(values[:3]) or not 1 <= values[3] <= 12:
            raise ValueError
        with get_db() as connection:
            cursor = dict_cursor(connection)
            cursor.execute(
                "UPDATE students SET usn = %s, name = %s, branch = %s, semester = %s "
                "WHERE student_id = %s",
                (*values, student_id),
            )
            updated = cursor.rowcount
    except ValueError:
        flash("Enter a USN, name, branch, and semester from 1 to 12.", "error")
    except IntegrityError:
        flash("That USN already exists or the student could not be updated.", "error")
    except (psycopg2.Error, RuntimeError):
        current_app.logger.exception("Unable to update student")
        flash("The student could not be updated.", "error")
    else:
        flash("Student updated." if updated else "Student not found.", "success" if updated else "error")
    return redirect(url_for("students.index"))


@students_bp.route("/<int:student_id>/delete", methods=["POST"])
def delete(student_id):
    try:
        with get_db() as connection:
            cursor = dict_cursor(connection)
            cursor.execute("DELETE FROM students WHERE student_id = %s", (student_id,))
            deleted = cursor.rowcount
    except IntegrityError:
        flash("This student has registrations or allocations and cannot be deleted.", "error")
    except (psycopg2.Error, RuntimeError):
        current_app.logger.exception("Unable to delete student")
        flash("The student could not be deleted.", "error")
    else:
        flash("Student deleted." if deleted else "Student not found.", "success" if deleted else "error")
    return redirect(url_for("students.index"))
