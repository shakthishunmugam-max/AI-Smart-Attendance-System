import os, sqlite3
from flask import g
from config import Config

def get_db():
    if "db" not in g:
        os.makedirs(os.path.dirname(Config.DATABASE), exist_ok=True)
        g.db = sqlite3.connect(Config.DATABASE)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db

def init_db():
    os.makedirs(os.path.dirname(Config.DATABASE), exist_ok=True)
    db = sqlite3.connect(Config.DATABASE)
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript("""
    CREATE TABLE IF NOT EXISTS admins(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      username TEXT UNIQUE NOT NULL,
      password_hash TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS students(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      name TEXT NOT NULL,
      roll_no TEXT UNIQUE NOT NULL,
      department TEXT NOT NULL,
      year TEXT NOT NULL,
      consent_at TEXT NOT NULL,
      active INTEGER NOT NULL DEFAULT 1
    );
    CREATE TABLE IF NOT EXISTS attendance(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
      attendance_date TEXT NOT NULL,
      marked_at TEXT NOT NULL,
      source TEXT NOT NULL,
      UNIQUE(student_id, attendance_date)
    );
    """)
    from werkzeug.security import generate_password_hash
    if not db.execute("SELECT id FROM admins WHERE username='admin'").fetchone():
        db.execute("INSERT INTO admins(username,password_hash) VALUES(?,?)",
                   ("admin", generate_password_hash("ChangeMe123!")))
    db.commit()
    db.close()

def close_db(exception=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()
