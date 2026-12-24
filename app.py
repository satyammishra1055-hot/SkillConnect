from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
import sqlite3
from pathlib import Path

app = Flask(__name__)
app.secret_key = "change-this-secret-key-before-deployment"
DB_PATH = Path(__file__).with_name("skillconnect.db")

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    with get_db() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            branch TEXT DEFAULT '',
            year TEXT DEFAULT '',
            bio TEXT DEFAULT '',
            skills TEXT DEFAULT '',
            interests TEXT DEFAULT '',
            looking_for_team INTEGER DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS teams (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT NOT NULL,
            required_skills TEXT DEFAULT '',
            max_members INTEGER DEFAULT 4,
            creator_id INTEGER NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(creator_id) REFERENCES users(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS team_members (
            team_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            role TEXT DEFAULT 'member',
            PRIMARY KEY(team_id, user_id),
            FOREIGN KEY(team_id) REFERENCES teams(id) ON DELETE CASCADE,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS join_requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            team_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            status TEXT DEFAULT 'pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(team_id, user_id),
            FOREIGN KEY(team_id) REFERENCES teams(id) ON DELETE CASCADE,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        );
        """)
        db.commit()

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

def current_user():
    if "user_id" not in session:
        return None
    with get_db() as db:
        return db.execute("SELECT * FROM users WHERE id = ?", (session["user_id"],)).fetchone()

@app.context_processor
def inject_user():
    return {"logged_in_user": current_user()}

@app.route("/")
def index():
    with get_db() as db:
        stats = {
            "students": db.execute("SELECT COUNT(*) FROM users").fetchone()[0],
            "teams": db.execute("SELECT COUNT(*) FROM teams").fetchone()[0],
            "open_profiles": db.execute("SELECT COUNT(*) FROM users WHERE looking_for_team = 1").fetchone()[0]
        }
        teams = db.execute("""
            SELECT t.*, u.name AS creator_name,
            (SELECT COUNT(*) FROM team_members tm WHERE tm.team_id=t.id) AS member_count
            FROM teams t JOIN users u ON u.id=t.creator_id
            ORDER BY t.created_at DESC LIMIT 3
        """).fetchall()
    return render_template("index.html", stats=stats, teams=teams)

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if not name or not email or len(password) < 6:
            flash("Enter your name, a valid email and a password of at least 6 characters.", "danger")
            return render_template("register.html")
        try:
            with get_db() as db:
                db.execute("INSERT INTO users (name,email,password_hash) VALUES (?,?,?)",
                           (name, email, generate_password_hash(password)))
                db.commit()
                user_id = db.execute("SELECT id FROM users WHERE email=?", (email,)).fetchone()["id"]
            session["user_id"] = user_id
            flash("Account created. Complete your student profile!", "success")
            return redirect(url_for("edit_profile"))
        except sqlite3.IntegrityError:
            flash("That email is already registered.", "danger")
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        with get_db() as db:
            user = db.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id"]
            flash("Welcome back!", "success")
            return redirect(url_for("dashboard"))
        flash("Incorrect email or password.", "danger")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("index"))

@app.route("/dashboard")
@login_required
def dashboard():
    uid = session["user_id"]
    with get_db() as db:
        user = db.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
        teams = db.execute("""
            SELECT t.*, tm.role,
            (SELECT COUNT(*) FROM team_members x WHERE x.team_id=t.id) AS member_count
            FROM team_members tm JOIN teams t ON t.id=tm.team_id
            WHERE tm.user_id=? ORDER BY t.created_at DESC
        """, (uid,)).fetchall()
        requests = db.execute("""
            SELECT jr.*, t.name AS team_name, u.name AS requester_name
            FROM join_requests jr JOIN teams t ON t.id=jr.team_id
            JOIN users u ON u.id=jr.user_id
            WHERE t.creator_id=? AND jr.status='pending'
            ORDER BY jr.created_at DESC
        """, (uid,)).fetchall()
    return render_template("dashboard.html", user=user, teams=teams, requests=requests)

@app.route("/profile/edit", methods=["GET", "POST"])
@login_required
def edit_profile():
    uid = session["user_id"]
    with get_db() as db:
        user = db.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
        if request.method == "POST":
            db.execute("""UPDATE users SET name=?, branch=?, year=?, bio=?, skills=?, interests=?, looking_for_team=?
                          WHERE id=?""",
                       (request.form.get("name","").strip(), request.form.get("branch","").strip(),
                        request.form.get("year","").strip(), request.form.get("bio","").strip(),
                        request.form.get("skills","").strip(), request.form.get("interests","").strip(),
                        1 if request.form.get("looking_for_team") else 0, uid))
            db.commit()
            flash("Profile updated successfully.", "success")
            return redirect(url_for("dashboard"))
    return render_template("edit_profile.html", user=user)

@app.route("/students")
@login_required
def students():
    q = request.args.get("q", "").strip()
    branch = request.args.get("branch", "").strip()
    with get_db() as db:
        sql = "SELECT * FROM users WHERE id != ?"
        params = [session["user_id"]]
        if q:
            sql += " AND (name LIKE ? OR skills LIKE ? OR interests LIKE ?)"
            params += [f"%{q}%"] * 3
        if branch:
            sql += " AND branch LIKE ?"
            params.append(f"%{branch}%")
        sql += " ORDER BY name"
        people = db.execute(sql, params).fetchall()
    return render_template("students.html", people=people, q=q, branch=branch)

@app.route("/teams")
@login_required
def teams():
    q = request.args.get("q", "").strip()
    with get_db() as db:
        rows = db.execute("""
            SELECT t.*, u.name AS creator_name,
            (SELECT COUNT(*) FROM team_members tm WHERE tm.team_id=t.id) AS member_count
            FROM teams t JOIN users u ON u.id=t.creator_id
            WHERE t.name LIKE ? OR t.description LIKE ? OR t.required_skills LIKE ?
            ORDER BY t.created_at DESC
        """, (f"%{q}%", f"%{q}%", f"%{q}%")).fetchall()
        memberships = {r["team_id"] for r in db.execute(
            "SELECT team_id FROM team_members WHERE user_id=?", (session["user_id"],)).fetchall()}
        pending = {r["team_id"] for r in db.execute(
            "SELECT team_id FROM join_requests WHERE user_id=? AND status='pending'",
            (session["user_id"],)).fetchall()}
    return render_template("teams.html", teams=rows, memberships=memberships, pending=pending, q=q)

@app.route("/teams/create", methods=["GET", "POST"])
@login_required
def create_team():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        description = request.form.get("description", "").strip()
        skills = request.form.get("required_skills", "").strip()
        try:
            max_members = max(2, min(20, int(request.form.get("max_members", 4))))
        except ValueError:
            max_members = 4
        if not name or not description:
            flash("Team name and description are required.", "danger")
            return render_template("create_team.html")
        with get_db() as db:
            cur = db.execute("""INSERT INTO teams (name,description,required_skills,max_members,creator_id)
                                VALUES (?,?,?,?,?)""",
                             (name, description, skills, max_members, session["user_id"]))
            team_id = cur.lastrowid
            db.execute("INSERT INTO team_members (team_id,user_id,role) VALUES (?,?,?)",
                       (team_id, session["user_id"], "leader"))
            db.commit()
        flash("Your team has been created.", "success")
        return redirect(url_for("teams"))
    return render_template("create_team.html")

@app.route("/teams/<int:team_id>/join", methods=["POST"])
@login_required
def join_team(team_id):
    uid = session["user_id"]
    with get_db() as db:
        team = db.execute("SELECT * FROM teams WHERE id=?", (team_id,)).fetchone()
        if not team:
            flash("Team not found.", "danger")
        elif team["creator_id"] == uid:
            flash("You already lead this team.", "info")
        else:
            member = db.execute("SELECT 1 FROM team_members WHERE team_id=? AND user_id=?",
                                (team_id, uid)).fetchone()
            pending = db.execute("SELECT 1 FROM join_requests WHERE team_id=? AND user_id=? AND status='pending'",
                                 (team_id, uid)).fetchone()
            count = db.execute("SELECT COUNT(*) FROM team_members WHERE team_id=?", (team_id,)).fetchone()[0]
            if member:
                flash("You are already a member.", "info")
            elif pending:
                flash("Your request is already pending.", "info")
            elif count >= team["max_members"]:
                flash("This team is full.", "warning")
            else:
                db.execute("""INSERT INTO join_requests (team_id,user_id,status) VALUES (?,?, 'pending')
                              ON CONFLICT(team_id,user_id) DO UPDATE SET status='pending'""", (team_id, uid))
                db.commit()
                flash("Join request sent to the team leader.", "success")
    return redirect(url_for("teams"))

@app.route("/requests/<int:request_id>/<action>", methods=["POST"])
@login_required
def handle_request(request_id, action):
    if action not in ("accept", "reject"):
        flash("Invalid action.", "danger")
        return redirect(url_for("dashboard"))
    with get_db() as db:
        req = db.execute("""
            SELECT jr.*, t.creator_id, t.max_members
            FROM join_requests jr JOIN teams t ON t.id=jr.team_id WHERE jr.id=?
        """, (request_id,)).fetchone()
        if not req or req["creator_id"] != session["user_id"]:
            flash("You are not allowed to manage this request.", "danger")
        elif req["status"] != "pending":
            flash("This request has already been handled.", "info")
        elif action == "accept":
            count = db.execute("SELECT COUNT(*) FROM team_members WHERE team_id=?",
                               (req["team_id"],)).fetchone()[0]
            if count >= req["max_members"]:
                flash("Team is full; request could not be accepted.", "warning")
            else:
                db.execute("INSERT OR IGNORE INTO team_members (team_id,user_id,role) VALUES (?,?, 'member')",
                           (req["team_id"], req["user_id"]))
                db.execute("UPDATE join_requests SET status='accepted' WHERE id=?", (request_id,))
                db.commit()
                flash("Student added to your team.", "success")
        else:
            db.execute("UPDATE join_requests SET status='rejected' WHERE id=?", (request_id,))
            db.commit()
            flash("Request rejected.", "info")
    return redirect(url_for("dashboard"))

@app.route("/teams/<int:team_id>")
@login_required
def team_detail(team_id):
    with get_db() as db:
        team = db.execute("""
            SELECT t.*, u.name AS creator_name FROM teams t
            JOIN users u ON u.id=t.creator_id WHERE t.id=?
        """, (team_id,)).fetchone()
        if not team:
            flash("Team not found.", "danger")
            return redirect(url_for("teams"))
        members = db.execute("""
            SELECT u.id,u.name,u.branch,u.year,u.skills,tm.role
            FROM team_members tm JOIN users u ON u.id=tm.user_id
            WHERE tm.team_id=? ORDER BY CASE tm.role WHEN 'leader' THEN 0 ELSE 1 END,u.name
        """, (team_id,)).fetchall()
        is_member = db.execute("SELECT 1 FROM team_members WHERE team_id=? AND user_id=?",
                               (team_id, session["user_id"])).fetchone() is not None
        pending = db.execute("SELECT 1 FROM join_requests WHERE team_id=? AND user_id=? AND status='pending'",
                             (team_id, session["user_id"])).fetchone() is not None
    return render_template("team_detail.html", team=team, members=members, is_member=is_member, pending=pending)

if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=5000, debug=True)
