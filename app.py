from flask import (
    Flask, render_template, request, redirect,
    url_for, flash, session
)
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
import sqlite3

import database

app = Flask(__name__)
app.config["SECRET_KEY"] = "replace-this-with-a-long-random-secret-key"


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to continue.", "error")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


@app.route("/")
def index():
    movies = database.get_all_movies()
    return render_template("index.html", movies=movies)


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not name or not email or len(password) < 6:
            flash("Enter valid details. Password must be at least 6 characters.", "error")
            return render_template("register.html")

        try:
            password_hash = generate_password_hash(password)
            database.create_user(name, email, password_hash)
            flash("Registration successful. Please log in.", "success")
            return redirect(url_for("login"))
        except sqlite3.IntegrityError:
            flash("Email already registered.", "error")

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = database.get_user_by_email(email)

        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            return redirect(url_for("index"))

        flash("Invalid email or password.", "error")

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("Logged out successfully.", "success")
    return redirect(url_for("index"))


@app.route("/movie/<int:movie_id>")
def movie_details(movie_id):
    movie, shows = database.get_movie_and_shows(movie_id)

    if movie is None:
        flash("Movie not found.", "error")
        return redirect(url_for("index"))

    return render_template("movie.html", movie=movie, shows=shows)


@app.route("/book/<int:show_id>", methods=["GET", "POST"])
@login_required
def book(show_id):
    show = database.get_show(show_id)

    if show is None:
        flash("Show not found.", "error")
        return redirect(url_for("index"))

    occupied = database.get_booked_seats(show_id)

    if request.method == "POST":
        selected = request.form.getlist("seats")

        valid_seats = {
            f"{row}{number}"
            for row in "ABCDEF"
            for number in range(1, 9)
        }

        if (
            not selected
            or len(selected) != len(set(selected))
            or not set(selected).issubset(valid_seats)
        ):
            flash("Please select valid seats.", "error")

        elif set(selected) & occupied:
            flash("Some selected seats are already booked.", "error")
            occupied = database.get_booked_seats(show_id)

        else:
            try:
                booking_id = database.create_booking(
                    session["user_id"], show_id, selected, show["price"]
                )
                return redirect(url_for(
                    "confirmation", booking_id=booking_id
                ))
            except sqlite3.IntegrityError:
                flash("A selected seat was just booked. Please select again.", "error")
                occupied = database.get_booked_seats(show_id)

    return render_template("seats.html", show=show, occupied=occupied)


@app.route("/confirmation/<int:booking_id>")
@login_required
def confirmation(booking_id):
    booking = database.get_booking_for_user(
        booking_id, session["user_id"]
    )

    if booking is None:
        flash("Booking not found.", "error")
        return redirect(url_for("history"))

    return render_template("confirmation.html", booking=booking)


@app.route("/history")
@login_required
def history():
    bookings = database.get_user_bookings(session["user_id"])
    return render_template("history.html", bookings=bookings)


if __name__ == "__main__":
    database.init_db()
    app.run(debug=True)
