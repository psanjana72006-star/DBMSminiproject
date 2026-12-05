import psycopg2
from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from psycopg2 import IntegrityError

from database.db import dict_cursor, get_db

allocations_bp = Blueprint("allocations", __name__)


def plan_seats(pending, rooms, exam_id):
    """Return insert tuples for pending registrations or reject insufficient capacity."""
    available = sum(max(0, room["capacity"] - room["used"]) for room in rooms)
    if len(pending) > available:
        raise ValueError("capacity")

    seats = []
    room_index = 0
    seat_number = rooms[0]["highest_seat"] + 1 if rooms else 1
    for registration in pending:
        while room_index < len(rooms) and seat_number > rooms[room_index]["capacity"]:
            room_index += 1
            if room_index < len(rooms):
                seat_number = rooms[room_index]["highest_seat"] + 1
        if room_index >= len(rooms):
            raise ValueError("capacity")
        room = rooms[room_index]
        seats.append(
            (
                registration["registration_id"],
                exam_id,
                registration["student_id"],
                room["room_id"],
                seat_number,
            )
        )
        seat_number += 1
    return seats


@allocations_bp.route("/allocations", methods=["GET", "POST"])
def allocate():
    if request.method == "POST":
        try:
            exam_id = int(request.form.get("exam_id", ""))
            with get_db() as connection:
                cursor = dict_cursor(connection)
                # Serialize allocation attempts for this exam before checking capacity.
                cursor.execute("SELECT exam_id FROM exams WHERE exam_id=%s FOR UPDATE", (exam_id,))
                if not cursor.fetchone():
                    raise ValueError("exam")

                cursor.execute(
                    "SELECT r.registration_id, r.student_id FROM registrations r "
                    "WHERE r.exam_id=%s AND NOT EXISTS "
                    "(SELECT 1 FROM allocations a WHERE a.registration_id=r.registration_id) "
                    "ORDER BY r.registration_id",
                    (exam_id,),
                )
                pending = cursor.fetchall()
                if not pending:
                    raise ValueError("empty")

                cursor.execute("SELECT room_id FROM rooms ORDER BY room_number FOR UPDATE")
                cursor.execute(
                    "SELECT rm.room_id, rm.room_number, rm.capacity, "
                    "COALESCE(MAX(a.seat_number), 0) AS highest_seat, COUNT(a.allocation_id) AS used "
                    "FROM rooms rm LEFT JOIN allocations a ON a.room_id=rm.room_id AND a.exam_id=%s "
                    "GROUP BY rm.room_id, rm.room_number, rm.capacity ORDER BY rm.room_number",
                    (exam_id,),
                )
                rooms = cursor.fetchall()
                seats = plan_seats(pending, rooms, exam_id)
                cursor.executemany(
                    "INSERT INTO allocations "
                    "(registration_id, exam_id, student_id, room_id, seat_number) "
                    "VALUES (%s, %s, %s, %s, %s)",
                    seats,
                )
        except ValueError as error:
            messages = {
                "exam": "Select an existing exam.",
                "empty": "There are no unallocated registrations for this exam.",
                "capacity": "There is not enough remaining room capacity. No seats were saved.",
            }
            flash(messages.get(str(error), "The allocation request is invalid."), "error")
        except IntegrityError:
            flash(
                "The allocation conflicted with an existing seat or registration. "
                "No seats were saved; refresh and try again.",
                "error",
            )
        except (psycopg2.Error, RuntimeError):
            current_app.logger.exception("Unable to allocate exam seats")
            flash("Seat allocation failed. No seats were saved.", "error")
        else:
            flash(f"Successfully allocated {len(seats)} seat(s).", "success")
        return redirect(url_for("allocations.allocate"))

    try:
        with get_db() as connection:
            cursor = dict_cursor(connection)
            cursor.execute(
                "SELECT e.exam_id, e.subject_code, e.subject_name, e.semester, e.exam_date, "
                "(SELECT COUNT(*) FROM registrations r WHERE r.exam_id=e.exam_id) AS registered, "
                "(SELECT COUNT(*) FROM allocations a WHERE a.exam_id=e.exam_id) AS allocated "
                "FROM exams e ORDER BY e.exam_date"
            )
            exams = cursor.fetchall()
            cursor.execute(
                "SELECT COALESCE(SUM(capacity), 0) AS capacity FROM rooms"
            )
            capacity = cursor.fetchone()["capacity"]
    except (psycopg2.Error, RuntimeError):
        current_app.logger.exception("Unable to load allocation page")
        exams, capacity = [], 0
        flash("Allocation data could not be loaded. Check your database connection.", "error")
    return render_template("allocations.html", exams=exams, capacity=capacity)


@allocations_bp.route("/reports")
def reports():
    exam_id = request.args.get("exam_id", "").strip()
    usn = request.args.get("usn", "").strip()
    name = request.args.get("name", "").strip()
    try:
        selected_exam = int(exam_id) if exam_id else None
    except ValueError:
        selected_exam = None
        flash("Choose a valid exam filter.", "error")

    try:
        with get_db() as connection:
            cursor = dict_cursor(connection)
            cursor.execute(
                "SELECT exam_id, subject_code, subject_name, exam_date, exam_time "
                "FROM exams ORDER BY exam_date"
            )
            exams = cursor.fetchall()
            cursor.execute(
                "SELECT a.allocation_id, s.usn, s.name, s.branch, s.semester, "
                "e.exam_id, e.subject_code, e.subject_name, e.exam_date, e.exam_time, "
                "rm.room_number, a.seat_number "
                "FROM allocations a JOIN students s USING (student_id) "
                "JOIN exams e USING (exam_id) JOIN rooms rm USING (room_id) "
                "WHERE (%s IS NULL OR e.exam_id=%s) "
                "AND (%s='' OR s.usn ILIKE %s) AND (%s='' OR s.name ILIKE %s) "
                "ORDER BY e.exam_date, e.exam_id, rm.room_number, a.seat_number",
                (selected_exam, selected_exam, usn, f"%{usn}%", name, f"%{name}%"),
            )
            allocations = cursor.fetchall()
    except (psycopg2.Error, RuntimeError):
        current_app.logger.exception("Unable to load allocation reports")
        exams, allocations = [], []
        flash("Allocation reports could not be loaded. Check your database connection.", "error")
    room_groups = []
    for allocation in allocations:
        key = (allocation["exam_id"], allocation["room_number"])
        if not room_groups or room_groups[-1]["key"] != key:
            room_groups.append(
                {
                    "key": key,
                    "subject_code": allocation["subject_code"],
                    "exam_date": allocation["exam_date"],
                    "room_number": allocation["room_number"],
                    "students": [],
                }
            )
        room_groups[-1]["students"].append(allocation)
    return render_template(
        "reports.html", exams=exams, allocations=allocations, room_groups=room_groups,
        selected_exam=selected_exam, usn=usn, name=name
    )


@allocations_bp.route("/reports/slip/<int:allocation_id>")
def slip(allocation_id):
    try:
        with get_db() as connection:
            cursor = dict_cursor(connection)
            cursor.execute(
                "SELECT s.name, s.usn, s.branch, s.semester, e.subject_code, e.subject_name, "
                "e.exam_date, e.exam_time, rm.room_number, a.seat_number "
                "FROM allocations a JOIN students s USING (student_id) "
                "JOIN exams e USING (exam_id) JOIN rooms rm USING (room_id) "
                "WHERE a.allocation_id=%s",
                (allocation_id,),
            )
            row = cursor.fetchone()
    except (psycopg2.Error, RuntimeError):
        current_app.logger.exception("Unable to load seat allotment slip")
        flash("The seat allotment slip could not be loaded.", "error")
        return redirect(url_for("allocations.reports"))
    if not row:
        flash("That seat allotment was not found.", "error")
        return redirect(url_for("allocations.reports"))
    return render_template("slip.html", row=row)
