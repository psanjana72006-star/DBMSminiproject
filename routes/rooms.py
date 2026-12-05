import psycopg2
from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from psycopg2 import IntegrityError

from database.db import dict_cursor, get_db

rooms_bp = Blueprint("rooms", __name__, url_prefix="/rooms")


def _values():
    number = request.form.get("room_number", "").strip()
    capacity = int(request.form.get("capacity", ""))
    if not number or capacity < 1:
        raise ValueError
    return number, capacity


@rooms_bp.route("/", methods=["GET", "POST"])
def index():
    if request.method == "POST":
        try:
            values = _values()
            with get_db() as connection:
                cursor = dict_cursor(connection)
                cursor.execute(
                    "INSERT INTO rooms (room_number, capacity) VALUES (%s, %s)", values
                )
        except ValueError:
            flash("Enter a room number and a positive capacity.", "error")
        except IntegrityError:
            flash("That room number already exists or the room could not be saved.", "error")
        except (psycopg2.Error, RuntimeError):
            current_app.logger.exception("Unable to create room")
            flash("The room could not be saved.", "error")
        else:
            flash("Room added successfully.", "success")
        return redirect(url_for("rooms.index"))

    try:
        with get_db() as connection:
            cursor = dict_cursor(connection)
            cursor.execute(
                "SELECT r.room_id, r.room_number, r.capacity, "
                "(SELECT COUNT(*) FROM allocations a WHERE a.room_id=r.room_id) AS allocated "
                "FROM rooms r ORDER BY r.room_number"
            )
            rooms = cursor.fetchall()
    except (psycopg2.Error, RuntimeError):
        current_app.logger.exception("Unable to load rooms")
        rooms = []
        flash("Rooms could not be loaded. Check your database connection.", "error")
    return render_template("rooms.html", rooms=rooms)


@rooms_bp.route("/<int:room_id>/edit", methods=["POST"])
def edit(room_id):
    try:
        values = _values()
        with get_db() as connection:
            cursor = dict_cursor(connection)
            cursor.execute(
                "SELECT COALESCE(MAX(seat_number), 0) AS highest_seat "
                "FROM allocations WHERE room_id=%s",
                (room_id,),
            )
            used = cursor.fetchone()["highest_seat"]
            if values[1] < used:
                raise ValueError("capacity")
            cursor.execute(
                "UPDATE rooms SET room_number=%s, capacity=%s WHERE room_id=%s",
                (*values, room_id),
            )
            updated = cursor.rowcount
    except ValueError as error:
        flash(
            "Capacity must be positive and cannot be less than the number of seats already allocated."
            if str(error) == "capacity"
            else "Enter a room number and a positive capacity.",
            "error",
        )
    except IntegrityError:
        flash("That room number already exists or the room could not be updated.", "error")
    except (psycopg2.Error, RuntimeError):
        current_app.logger.exception("Unable to update room")
        flash("The room could not be updated.", "error")
    else:
        flash("Room updated." if updated else "Room not found.", "success" if updated else "error")
    return redirect(url_for("rooms.index"))


@rooms_bp.route("/<int:room_id>/delete", methods=["POST"])
def delete(room_id):
    try:
        with get_db() as connection:
            cursor = dict_cursor(connection)
            cursor.execute("DELETE FROM rooms WHERE room_id = %s", (room_id,))
            deleted = cursor.rowcount
    except IntegrityError:
        flash("This room has allocations and cannot be deleted.", "error")
    except (psycopg2.Error, RuntimeError):
        current_app.logger.exception("Unable to delete room")
        flash("The room could not be deleted.", "error")
    else:
        flash("Room deleted." if deleted else "Room not found.", "success" if deleted else "error")
    return redirect(url_for("rooms.index"))
