from functools import wraps
import os
import sqlite3

from flask import (
    Flask,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash


BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DATABASE = os.path.join(BASE_DIR, "database.db")
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
PERIODS = [1, 2, 3, 4, 5, 6]


def create_app():
    app = Flask(__name__)
    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-school-timetable-secret")
    app.config["DATABASE"] = DATABASE

    @app.before_request
    def before_request():
        g.db = get_db()

    @app.teardown_appcontext
    def close_db(error):
        db = g.pop("db", None)
        if db is not None:
            db.close()

    @app.route("/")
    def index():
        return redirect(url_for("student"))

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            username = request.form.get("username", "").strip()
            password = request.form.get("password", "")
            teacher = g.db.execute(
                "SELECT * FROM teachers WHERE username = ?", (username,)
            ).fetchone()

            if teacher and check_password_hash(teacher["password_hash"], password):
                session.clear()
                session["teacher_id"] = teacher["id"]
                session["teacher_name"] = teacher["name"]
                flash("Welcome back, {0}.".format(teacher["name"]), "success")
                return redirect(url_for("admin"))

            flash("Invalid username or password.", "danger")

        return render_template("login.html")

    @app.route("/logout")
    def logout():
        session.clear()
        flash("You have been logged out.", "info")
        return redirect(url_for("login"))

    @app.route("/admin", methods=["GET", "POST"])
    @login_required
    def admin():
        if request.method == "POST":
            action = request.form.get("action")

            if action == "add_subject":
                name = request.form.get("name", "").strip()
                code = request.form.get("code", "").strip().upper()
                color = request.form.get("color", "#2563eb")
                if not name or not code:
                    flash("Subject name and code are required.", "warning")
                else:
                    try:
                        g.db.execute(
                            "INSERT INTO subjects (name, code, color) VALUES (?, ?, ?)",
                            (name, code, color),
                        )
                        g.db.commit()
                        flash("Subject added successfully.", "success")
                    except sqlite3.IntegrityError:
                        flash("A subject with that code already exists.", "danger")

            elif action == "edit_subject":
                subject_id = request.form.get("subject_id")
                name = request.form.get("name", "").strip()
                code = request.form.get("code", "").strip().upper()
                color = request.form.get("color", "#2563eb")
                if not name or not code:
                    flash("Subject name and code are required.", "warning")
                else:
                    try:
                        g.db.execute(
                            """
                            UPDATE subjects
                            SET name = ?, code = ?, color = ?
                            WHERE id = ?
                            """,
                            (name, code, color, subject_id),
                        )
                        g.db.commit()
                        flash("Subject updated successfully.", "success")
                    except sqlite3.IntegrityError:
                        flash("A subject with that code already exists.", "danger")

            elif action == "delete_subject":
                subject_id = request.form.get("subject_id")
                g.db.execute(
                    "UPDATE timetable SET subject_id = NULL WHERE subject_id = ?",
                    (subject_id,),
                )
                g.db.execute("DELETE FROM subjects WHERE id = ?", (subject_id,))
                g.db.commit()
                flash("Subject deleted and removed from timetable.", "info")

            elif action == "update_cell":
                day = request.form.get("day")
                period = request.form.get("period")
                subject_id = request.form.get("subject_id") or None
                if day not in DAYS or int(period) not in PERIODS:
                    flash("Invalid timetable slot.", "danger")
                else:
                    g.db.execute(
                        """
                        UPDATE timetable
                        SET subject_id = ?
                        WHERE day = ? AND period = ?
                        """,
                        (subject_id, day, period),
                    )
                    g.db.commit()
                    flash("Timetable slot updated.", "success")

            return redirect(url_for("admin"))

        subjects = get_subjects()
        timetable = get_timetable_grid()
        stats = get_stats()
        return render_template(
            "admin.html",
            days=DAYS,
            periods=PERIODS,
            subjects=subjects,
            timetable=timetable,
            stats=stats,
        )

    @app.route("/student")
    def student():
        return render_template(
            "student.html",
            days=DAYS,
            periods=PERIODS,
            timetable=get_timetable_grid(),
        )

    with app.app_context():
        init_db()

    return app


def get_db():
    db = sqlite3.connect(DATABASE)
    db.row_factory = sqlite3.Row
    return db


def login_required(view):
    @wraps(view)
    def wrapped_view(**kwargs):
        if session.get("teacher_id") is None:
            flash("Please log in as a teacher to continue.", "warning")
            return redirect(url_for("login"))
        return view(**kwargs)

    return wrapped_view


def init_db():
    db = get_db()
    # Core schema for authentication, subject management, and the timetable grid.
    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS teachers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            name TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS subjects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            code TEXT NOT NULL UNIQUE,
            color TEXT NOT NULL DEFAULT '#2563eb'
        );

        CREATE TABLE IF NOT EXISTS timetable (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            day TEXT NOT NULL,
            period INTEGER NOT NULL,
            subject_id INTEGER,
            UNIQUE(day, period),
            FOREIGN KEY(subject_id) REFERENCES subjects(id)
        );
        """
    )

    teacher_count = db.execute("SELECT COUNT(*) AS total FROM teachers").fetchone()["total"]
    if teacher_count == 0:
        # Seed one teacher account for the MVP.
        db.execute(
            "INSERT INTO teachers (username, password_hash, name) VALUES (?, ?, ?)",
            ("admin", generate_password_hash("admin123"), "Teacher Admin"),
        )

    subject_count = db.execute("SELECT COUNT(*) AS total FROM subjects").fetchone()["total"]
    if subject_count == 0:
        # Sample subjects make the application useful immediately on first run.
        sample_subjects = [
            ("Mathematics", "MATH", "#2563eb"),
            ("English", "ENG", "#16a34a"),
            ("Science", "SCI", "#dc2626"),
            ("History", "HIS", "#9333ea"),
            ("Computer Science", "CS", "#0891b2"),
            ("Physical Education", "PE", "#ea580c"),
        ]
        db.executemany(
            "INSERT INTO subjects (name, code, color) VALUES (?, ?, ?)",
            sample_subjects,
        )

    for day in DAYS:
        for period in PERIODS:
            # Keep one row for every day/period pair so every grid cell is editable.
            db.execute(
                "INSERT OR IGNORE INTO timetable (day, period, subject_id) VALUES (?, ?, NULL)",
                (day, period),
            )

    filled_slots = db.execute(
        "SELECT COUNT(*) AS total FROM timetable WHERE subject_id IS NOT NULL"
    ).fetchone()["total"]
    if filled_slots == 0:
        # Create a realistic starter timetable while leaving a couple of Friday slots free.
        subject_ids = [
            row["id"] for row in db.execute("SELECT id FROM subjects ORDER BY id").fetchall()
        ]
        assignments = []
        for day_index, day in enumerate(DAYS):
            for period_index, period in enumerate(PERIODS):
                if not (day_index == 4 and period_index in [4, 5]):
                    subject_id = subject_ids[(day_index + period_index) % len(subject_ids)]
                    assignments.append((subject_id, day, period))
        db.executemany(
            "UPDATE timetable SET subject_id = ? WHERE day = ? AND period = ?",
            assignments,
        )

    db.commit()
    db.close()


def get_subjects():
    return g.db.execute("SELECT * FROM subjects ORDER BY name").fetchall()


def get_timetable_grid():
    # Convert normalized rows into a nested dictionary for easy template rendering.
    rows = g.db.execute(
        """
        SELECT
            timetable.day,
            timetable.period,
            subjects.id AS subject_id,
            subjects.name AS subject_name,
            subjects.code AS subject_code,
            subjects.color AS subject_color
        FROM timetable
        LEFT JOIN subjects ON subjects.id = timetable.subject_id
        ORDER BY
            CASE timetable.day
                WHEN 'Monday' THEN 1
                WHEN 'Tuesday' THEN 2
                WHEN 'Wednesday' THEN 3
                WHEN 'Thursday' THEN 4
                WHEN 'Friday' THEN 5
            END,
            timetable.period
        """
    ).fetchall()

    grid = {day: {} for day in DAYS}
    for row in rows:
        grid[row["day"]][row["period"]] = row
    return grid


def get_stats():
    total_subjects = g.db.execute("SELECT COUNT(*) AS total FROM subjects").fetchone()["total"]
    filled_slots = g.db.execute(
        "SELECT COUNT(*) AS total FROM timetable WHERE subject_id IS NOT NULL"
    ).fetchone()["total"]
    total_slots = len(DAYS) * len(PERIODS)
    return {
        "total_subjects": total_subjects,
        "filled_slots": filled_slots,
        "empty_slots": total_slots - filled_slots,
    }


app = create_app()


if __name__ == "__main__":
    app.run(debug=True)
