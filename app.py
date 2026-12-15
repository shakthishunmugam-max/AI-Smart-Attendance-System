import os, csv, io, shutil
from datetime import date, datetime
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, flash, session, Response
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from config import Config
from database import init_db, get_db, close_db
from vision import train_model, recognize_faces, save_student_face

app = Flask(__name__)
app.config.from_object(Config)
os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
os.makedirs(app.config["MODEL_FOLDER"], exist_ok=True)
init_db()
app.teardown_appcontext(close_db)

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("admin_id"):
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        db = get_db()
        admin = db.execute("SELECT * FROM admins WHERE username=?", (username,)).fetchone()
        if admin and check_password_hash(admin["password_hash"], password):
            session.clear()
            session["admin_id"] = admin["id"]
            session["username"] = admin["username"]
            return redirect(url_for("dashboard"))
        flash("Invalid username or password.", "danger")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/")
@login_required
def dashboard():
    db = get_db()
    today = date.today().isoformat()
    total = db.execute("SELECT COUNT(*) n FROM students WHERE active=1").fetchone()["n"]
    present = db.execute("SELECT COUNT(*) n FROM attendance WHERE attendance_date=?", (today,)).fetchone()["n"]
    recent = db.execute("""SELECT a.*, s.name, s.roll_no FROM attendance a
        JOIN students s ON s.id=a.student_id ORDER BY a.marked_at DESC LIMIT 10""").fetchall()
    return render_template("dashboard.html", total=total, present=present,
                           absent=max(total-present, 0), recent=recent, today=today)

@app.route("/students", methods=["GET", "POST"])
@login_required
def students():
    db = get_db()
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        roll = request.form.get("roll_no", "").strip()
        department = request.form.get("department", "").strip()
        year = request.form.get("year", "").strip()
        consent = request.form.get("consent") == "yes"
        photo = request.files.get("photo")
        if not all([name, roll, department, year]) or not consent or not photo or not photo.filename:
            flash("Complete all fields, upload a clear face photo, and confirm informed consent.", "danger")
        elif db.execute("SELECT id FROM students WHERE roll_no=?", (roll,)).fetchone():
            flash("Roll number already exists.", "danger")
        else:
            student_id = db.execute("""INSERT INTO students(name,roll_no,department,year,consent_at)
                VALUES(?,?,?,?,?)""", (name, roll, department, year, datetime.now().isoformat())).lastrowid
            db.commit()
            try:
                save_student_face(student_id, photo)
                train_model()
                flash("Student registered and recognition model updated.", "success")
                return redirect(url_for("students"))
            except Exception as exc:
                db.execute("DELETE FROM students WHERE id=?", (student_id,))
                db.commit()
                shutil.rmtree(os.path.join(app.config["UPLOAD_FOLDER"], str(student_id)), ignore_errors=True)
                train_model()
                flash(f"Registration failed: {exc}", "danger")
    rows = db.execute("SELECT * FROM students ORDER BY name").fetchall()
    return render_template("students.html", students=rows)

@app.route("/students/<int:student_id>/delete", methods=["POST"])
@login_required
def delete_student(student_id):
    db = get_db()
    db.execute("DELETE FROM attendance WHERE student_id=?", (student_id,))
    db.execute("DELETE FROM students WHERE id=?", (student_id,))
    db.commit()
    shutil.rmtree(os.path.join(app.config["UPLOAD_FOLDER"], str(student_id)), ignore_errors=True)
    train_model()
    flash("Student and associated attendance records deleted.", "success")
    return redirect(url_for("students"))

@app.route("/attendance", methods=["GET", "POST"])
@login_required
def attendance():
    db = get_db()
    if request.method == "POST":
        student_id = request.form.get("student_id", type=int)
        mark_attendance(student_id, "manual")
        return redirect(url_for("attendance"))
    rows = db.execute("""SELECT s.id,s.name,s.roll_no,
        CASE WHEN a.id IS NULL THEN 0 ELSE 1 END present
        FROM students s LEFT JOIN attendance a ON a.student_id=s.id
        AND a.attendance_date=? WHERE s.active=1 ORDER BY s.name""",
        (date.today().isoformat(),)).fetchall()
    return render_template("attendance.html", students=rows, today=date.today().isoformat())

def mark_attendance(student_id, source):
    if not student_id:
        flash("Select a valid student.", "danger")
        return False
    db = get_db()
    student = db.execute("SELECT id FROM students WHERE id=? AND active=1", (student_id,)).fetchone()
    if not student:
        flash("Student not found or inactive.", "danger")
        return False
    try:
        db.execute("""INSERT INTO attendance(student_id,attendance_date,marked_at,source)
            VALUES(?,?,?,?)""", (student_id, date.today().isoformat(), datetime.now().isoformat(timespec="seconds"), source))
        db.commit()
        flash("Attendance marked.", "success")
        return True
    except Exception:
        flash("Attendance already recorded for today.", "warning")
        return False

@app.route("/camera", methods=["GET", "POST"])
@login_required
def camera():
    if request.method == "POST":
        image = request.files.get("frame")
        if not image:
            return {"ok": False, "message": "No image received"}, 400
        try:
            found = recognize_faces(image)
            marked = []
            for student_id in found:
                if mark_attendance_silent(student_id, "camera"):
                    marked.append(student_id)
            db = get_db()
            names = []
            for sid in found:
                row = db.execute("SELECT name,roll_no FROM students WHERE id=?", (sid,)).fetchone()
                if row:
                    names.append({"name": row["name"], "roll_no": row["roll_no"],
                                  "newly_marked": sid in marked})
            return {"ok": True, "recognized": names,
                    "message": f"{len(marked)} new attendance record(s) created."}
        except Exception as exc:
            return {"ok": False, "message": str(exc)}, 400
    return render_template("camera.html")

def mark_attendance_silent(student_id, source):
    db = get_db()
    try:
        db.execute("INSERT INTO attendance(student_id,attendance_date,marked_at,source) VALUES(?,?,?,?)",
                   (student_id, date.today().isoformat(), datetime.now().isoformat(timespec="seconds"), source))
        db.commit()
        return True
    except Exception:
        return False

@app.route("/reports")
@login_required
def reports():
    db = get_db()
    rows = db.execute("""SELECT s.id,s.name,s.roll_no,s.department,s.year,
        COUNT(a.id) attended FROM students s LEFT JOIN attendance a ON a.student_id=s.id
        GROUP BY s.id ORDER BY s.name""").fetchall()
    total_days = db.execute("SELECT COUNT(DISTINCT attendance_date) n FROM attendance").fetchone()["n"]
    report = []
    for r in rows:
        pct = round((r["attended"] / total_days) * 100, 1) if total_days else 0
        report.append({**dict(r), "percentage": pct, "risk": "At risk" if total_days and pct < 75 else "On track"})
    return render_template("reports.html", rows=report, total_days=total_days)

@app.route("/export")
@login_required
def export():
    db = get_db()
    rows = db.execute("""SELECT s.name,s.roll_no,s.department,s.year,a.attendance_date,a.marked_at,a.source
        FROM attendance a JOIN students s ON s.id=a.student_id ORDER BY a.attendance_date DESC,s.name""").fetchall()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Student", "Roll No", "Department", "Year", "Date", "Marked At", "Source"])
    for r in rows:
        writer.writerow(list(r))
    return Response(output.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=attendance_report.csv"})

if __name__ == "__main__":
    app.run(debug=app.config["DEBUG"], host="127.0.0.1", port=5000)
