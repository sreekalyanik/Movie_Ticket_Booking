import sqlite3
from pathlib import Path
from datetime import date, timedelta

DB_PATH = Path(__file__).with_name("movie_booking.db")


def get_db():
    connection = sqlite3.connect(DB_PATH, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def init_db():
    with get_db() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS movies (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            genre TEXT NOT NULL,
            duration TEXT NOT NULL,
            language TEXT NOT NULL,
            description TEXT NOT NULL,
            poster TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS shows (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            movie_id INTEGER NOT NULL,
            show_date TEXT NOT NULL,
            show_time TEXT NOT NULL,
            theatre TEXT NOT NULL,
            price INTEGER NOT NULL,
            FOREIGN KEY(movie_id) REFERENCES movies(id)
        );

        CREATE TABLE IF NOT EXISTS bookings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            show_id INTEGER NOT NULL,
            seats TEXT NOT NULL,
            total_amount INTEGER NOT NULL,
            booked_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(user_id) REFERENCES users(id),
            FOREIGN KEY(show_id) REFERENCES shows(id)
        );

        CREATE TABLE IF NOT EXISTS booked_seats (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            show_id INTEGER NOT NULL,
            seat_number TEXT NOT NULL,
            booking_id INTEGER NOT NULL,
            UNIQUE(show_id, seat_number),
            FOREIGN KEY(show_id) REFERENCES shows(id),
            FOREIGN KEY(booking_id) REFERENCES bookings(id)
        );
        """)

        movie_count = db.execute(
            "SELECT COUNT(*) FROM movies"
        ).fetchone()[0]

        if movie_count == 0:
            movies = [
                ("The Last Mission", "Action / Thriller", "2h 18m",
                 "English", "An undercover agent races against time.",
                 "https://images.unsplash.com/photo-1489599849927-2ee91c0b7f3b"),
                ("Dreams of Tomorrow", "Drama / Sci-Fi", "2h 05m",
                 "English", "A scientist discovers a way to send messages into the future.",
                 "https://images.unsplash.com/photo-1440404653325-ab127d49abc1"),
                ("The Great Adventure", "Adventure / Family", "1h 52m",
                 "Hindi", "A family embarks on an unforgettable journey.",
                 "https://images.unsplash.com/photo-1478720568477-152d9b164e26")
            ]

            db.executemany("""
                INSERT INTO movies
                (title, genre, duration, language, description, poster)
                VALUES (?, ?, ?, ?, ?, ?)
            """, movies)

            movie_ids = [
                row["id"] for row in
                db.execute("SELECT id FROM movies").fetchall()
            ]

            for movie_id in movie_ids:
                for day_offset in range(1, 4):
                    show_date = (
                        date.today() + timedelta(days=day_offset)
                    ).isoformat()

                    for show_time in (
                        "10:30 AM", "2:30 PM", "6:30 PM", "9:30 PM"
                    ):
                        db.execute("""
                            INSERT INTO shows
                            (movie_id, show_date, show_time, theatre, price)
                            VALUES (?, ?, ?, ?, ?)
                        """, (
                            movie_id, show_date, show_time,
                            "CineMax - Hyderabad", 180
                        ))


def get_all_movies():
    with get_db() as db:
        return db.execute(
            "SELECT * FROM movies ORDER BY id"
        ).fetchall()


def get_movie_and_shows(movie_id):
    with get_db() as db:
        movie = db.execute(
            "SELECT * FROM movies WHERE id = ?", (movie_id,)
        ).fetchone()

        shows = db.execute("""
            SELECT * FROM shows
            WHERE movie_id = ? AND show_date >= ?
            ORDER BY show_date, id
        """, (movie_id, date.today().isoformat())).fetchall()

        return movie, shows


def create_user(name, email, password_hash):
    with get_db() as db:
        db.execute("""
            INSERT INTO users (name, email, password_hash)
            VALUES (?, ?, ?)
        """, (name, email, password_hash))


def get_user_by_email(email):
    with get_db() as db:
        return db.execute(
            "SELECT * FROM users WHERE email = ?", (email,)
        ).fetchone()


def get_show(show_id):
    with get_db() as db:
        return db.execute("""
            SELECT shows.*, movies.title
            FROM shows
            JOIN movies ON movies.id = shows.movie_id
            WHERE shows.id = ?
        """, (show_id,)).fetchone()


def get_booked_seats(show_id):
    with get_db() as db:
        rows = db.execute("""
            SELECT seat_number FROM booked_seats
            WHERE show_id = ?
        """, (show_id,)).fetchall()
        return {row["seat_number"] for row in rows}


def create_booking(user_id, show_id, selected_seats, price):
    """Insert booking and seats atomically; return booking ID."""
    total = len(selected_seats) * price

    with get_db() as db:
        db.execute("BEGIN IMMEDIATE")

        cursor = db.execute("""
            INSERT INTO bookings
            (user_id, show_id, seats, total_amount)
            VALUES (?, ?, ?, ?)
        """, (user_id, show_id, ", ".join(selected_seats), total))

        booking_id = cursor.lastrowid

        db.executemany("""
            INSERT INTO booked_seats
            (show_id, seat_number, booking_id)
            VALUES (?, ?, ?)
        """, [
            (show_id, seat, booking_id) for seat in selected_seats
        ])

        db.commit()
        return booking_id


def get_booking_for_user(booking_id, user_id):
    with get_db() as db:
        return db.execute("""
            SELECT bookings.*, movies.title,
                   shows.show_date, shows.show_time, shows.theatre
            FROM bookings
            JOIN shows ON shows.id = bookings.show_id
            JOIN movies ON movies.id = shows.movie_id
            WHERE bookings.id = ? AND bookings.user_id = ?
        """, (booking_id, user_id)).fetchone()


def get_user_bookings(user_id):
    with get_db() as db:
        return db.execute("""
            SELECT bookings.*, movies.title,
                   shows.show_date, shows.show_time, shows.theatre
            FROM bookings
            JOIN shows ON shows.id = bookings.show_id
            JOIN movies ON movies.id = shows.movie_id
            WHERE bookings.user_id = ?
            ORDER BY bookings.id DESC
        """, (user_id,)).fetchall()
