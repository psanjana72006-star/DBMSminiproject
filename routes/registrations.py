import psycopg2
from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from psycopg2 import IntegrityError

from database.db import dict_cursor, get_db

registrations_bp = Blueprint("registrations", __name__, url_prefix="/registrations")


@registrations_bp.route("/", methods=["GET", "POST"])
def index():
    if request.method == "POST":
        try:
            student_id = int(request.form.get("student_id", ""))
            exam_id = int(request.form.get("exam_id", ""))
            with get_db() as connection:
                cursor = dict_cursor(connection)
                cursor.execute(
                    "SELECT s.semester AS student_semester, e.semester AS exam_semester "
                    "FROM students s CROSS JOIN exams e "
                    "WHERE s.student_id=%s AND e.exam_id=%s",
                    (student_id, exam_id),
                )
                pair = cursor.fetchone()
                if not pair:
                    raise ValueError("missing")
                if pair["student_semester"] != pair["exam_semester"]:
                    raise ValueError("semester")
                cursor.execute(
                    "INSERT INTO registrations (student_id, exam_id) VALUES (%s, %s)",
                    (student_id, exam_id),
                )
        except ValueError as error:
            flash(
                "Choose an existing student and exam."
                if str(error) == "missing"
                else "Student semester must match the exam semester.",
                "error",
            )
        except IntegrityError:
            flash("This student is already registered for that exam.", "error")
        except (psycopg2.Error, RuntimeError):
            current_app.logger.exception("Unable to create registration")
            flash("The registration could not be saved.", "error")
        else:
            flash("Student registered successfully.", "success")
        return redirect(url_for("registrations.index"))

    try:
        with get_db() as connection:
            cursor = dict_cursor(connection)
            cursor.execute(
                "SELECT r.registration_id, s.usn, s.name, s.branch, s.semester, "
                "e.subject_code, e.subject_name, e.exam_date, e.exam_time, "
                "a.allocation_id "
                "FROM registrations r JOIN students s USING (student_id) "
                "JOIN exams e USING (exam_id) "
                "LEFT JOIN allocations a ON a.registration_id=r.registration_id "
                "ORDER BY e.exam_date, s.name"
            )
            registrations = cursor.fetchall()
            cursor.execute(
                "SELECT student_id, usn, name, branch, semester FROM students ORDER BY name"
            )
            students = cursor.fetchall()
            cursor.execute(
                "SELECT exam_id, subject_code, subject_name, semester, exam_date FROM exams "
                "ORDER BY exam_date"
            )
            exams = cursor.fetchall()
    except (psycopg2.Error, RuntimeError):
        current_app.logger.exception("Unable to load registrations")
        registrations, students, exams = [], [], []
        flash("Registration data could not be loaded. Check your database connection.", "error")
    return render_template(
        "registrations.html", registrations=registrations, students=students, exams=exams
    )
