from datetime import date, time

import psycopg2
from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from psycopg2 import IntegrityError

from database.db import dict_cursor, get_db

exams_bp = Blueprint("exams", __name__, url_prefix="/exams")


def _values():
    subject_code = request.form.get("subject_code", "").strip().upper()
    subject_name = request.form.get("subject_name", "").strip()
    semester = int(request.form.get("semester", ""))
    exam_date = date.fromisoformat(request.form.get("exam_date", ""))
    exam_time = time.fromisoformat(request.form.get("exam_time", ""))
    if not subject_code or not subject_name or not 1 <= semester <= 12:
        raise ValueError
    return subject_code, subject_name, semester, exam_date, exam_time


@exams_bp.route("/", methods=["GET", "POST"])
def index():
    if request.method == "POST":
        try:
            values = _values()
            with get_db() as connection:
                cursor = dict_cursor(connection)
                cursor.execute(
                    "INSERT INTO exams (subject_code, subject_name, semester, exam_date, exam_time) "
                    "VALUES (%s, %s, %s, %s, %s)",
                    values,
                )
        except (ValueError, TypeError):
            flash("Complete all exam fields and enter a semester from 1 to 12.", "error")
        except IntegrityError:
            flash("The exam could not be saved because a unique or foreign-key rule was violated.", "error")
        except (psycopg2.Error, RuntimeError):
            current_app.logger.exception("Unable to create exam")
            flash("The exam could not be saved. Check the database and try again.", "error")
        else:
            flash("Exam added successfully.", "success")
        return redirect(url_for("exams.index"))

    try:
        with get_db() as connection:
            cursor = dict_cursor(connection)
            cursor.execute(
                "SELECT exam_id, subject_code, subject_name, semester, exam_date, exam_time "
                "FROM exams ORDER BY exam_date, exam_time"
            )
            exams = cursor.fetchall()
    except (psycopg2.Error, RuntimeError):
        current_app.logger.exception("Unable to load exams")
        exams = []
        flash("Exams could not be loaded. Check your database connection.", "error")
    return render_template("exams.html", exams=exams)


@exams_bp.route("/<int:exam_id>/edit", methods=["POST"])
def edit(exam_id):
    try:
        values = _values()
        with get_db() as connection:
            cursor = dict_cursor(connection)
            cursor.execute(
                "UPDATE exams SET subject_code=%s, subject_name=%s, semester=%s, exam_date=%s, "
                "exam_time=%s WHERE exam_id=%s",
                (*values, exam_id),
            )
            updated = cursor.rowcount
    except (ValueError, TypeError):
        flash("Complete all exam fields and enter a semester from 1 to 12.", "error")
    except IntegrityError:
        flash("The exam could not be updated because a database constraint was violated.", "error")
    except (psycopg2.Error, RuntimeError):
        current_app.logger.exception("Unable to update exam")
        flash("The exam could not be updated.", "error")
    else:
        flash("Exam updated." if updated else "Exam not found.", "success" if updated else "error")
    return redirect(url_for("exams.index"))


@exams_bp.route("/<int:exam_id>/delete", methods=["POST"])
def delete(exam_id):
    try:
        with get_db() as connection:
            cursor = dict_cursor(connection)
            cursor.execute("DELETE FROM exams WHERE exam_id = %s", (exam_id,))
            deleted = cursor.rowcount
    except IntegrityError:
        flash("This exam has registrations or allocations and cannot be deleted.", "error")
    except (psycopg2.Error, RuntimeError):
        current_app.logger.exception("Unable to delete exam")
        flash("The exam could not be deleted.", "error")
    else:
        flash("Exam deleted." if deleted else "Exam not found.", "success" if deleted else "error")
    return redirect(url_for("exams.index"))
