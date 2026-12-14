import webbrowser
import os
import sqlite3
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, session
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
UPLOAD_FOLDER = os.path.join('static', 'uploads')
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.secret_key = "cms_secret_key_2026"

def get_db():
    conn = sqlite3.connect("complaints.db")
    conn.row_factory = sqlite3.Row
    return conn

# डेटाबेस और टेबल्स बनाना
def init_db():
    conn = get_db()
    
    # 1. Users Table (Admin aur Normal User dono ke liye)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'user'
        )
    """)

    # 2. Complaints Table (user_id ke sath)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS complaints (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            description TEXT,
            status TEXT DEFAULT 'Open',
            created_at TEXT
        )
    """)

    # 3. Default Admin Account (admin@cms.com / admin123)
    admin = conn.execute("SELECT * FROM users WHERE email = 'admin@cms.com'").fetchone()
    if not admin:
        conn.execute("""
            INSERT INTO users (name, email, password, role)
            VALUES ('Main Admin', 'admin@cms.com', 'admin123', 'admin')
        """)

    conn.commit()
    conn.close()

init_db()

# ----------------- AUTH ROUTES -----------------

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"].strip()
        password = request.form["password"].strip()
        selected_role = request.form.get("role", "user")  # 'user' ya 'admin'

        conn = get_db()
        user = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        conn.close()

        is_valid = False
        if user:
            if user["password"] == password:
                is_valid = True
                hashed_pw = generate_password_hash(password)
                conn = get_db()
                conn.execute("UPDATE users SET password = ? WHERE id = ?", (hashed_pw, user["id"]))
                conn.commit()
                conn.close()
            elif check_password_hash(user["password"], password):
                is_valid = True

        if is_valid:
            # चेक करें कि चुना हुआ टैब और डेटाबेस का रोल मेल खाते हैं या नहीं
            if user["role"] != selected_role:
                if selected_role == "admin":
                    error = "यह एडमिन खाता नहीं है! कृपया 'Student / User' चुनकर लॉगिन करें।"
                else:
                    error = "यह यूज़र खाता नहीं है! कृपया 'Admin' चुनकर लॉगिन करें।"
                return render_template("login.html", error=error)

            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            session["role"] = user["role"]
            return redirect(url_for("dashboard"))
        else:
            return render_template("login.html", error="गलत ईमेल या पासवर्ड!")

    return render_template("login.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form["name"].strip()
        email = request.form["email"].strip()
        password = request.form["password"].strip()

        conn = get_db()
        try:
            hashed_password = generate_password_hash(password)
            conn.execute("INSERT INTO users (name, email, password, role) VALUES (?, ?, ?, 'user')",
             (name, email, hashed_password))
            conn.commit()
            conn.close()
            return redirect(url_for("login"))
        except sqlite3.IntegrityError:
            conn.close()
            return render_template("register.html", error="यह ईमेल पहले से रजिस्टर्ड है!")

    return render_template("register.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

# ----------------- DASHBOARD & ACTIONS -----------------
@app.route("/")
def home():
    return redirect(url_for("login"))
@app.route("/dashboard")
def dashboard():
    # Login check
    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_db()
    current_role = session.get("role")
    current_user_id = session.get("user_id")

    # Flow: Admin को सभी शिकायतें दिखेंगी, User को सिर्फ उसकी खुद की
    if current_role == "admin":
        complaints = conn.execute("SELECT * FROM complaints ORDER BY id DESC").fetchall()
    else:
        complaints = conn.execute("SELECT * FROM complaints WHERE user_id = ? ORDER BY id DESC", (current_user_id,)).fetchall()

    pending = sum(1 for c in complaints if c["status"] == "Open")
    in_progress = sum(1 for c in complaints if c["status"] == "In Progress")
    solved = sum(1 for c in complaints if c["status"] == "Closed")

    # Service Level Calculation
    total = len(complaints)
    if total > 0:
        service_level = round((solved / total) * 100, 1)
    else:
        service_level = 100.0

    conn.close()
    return render_template(
        "index.html",
        complaints=complaints,
        pending=pending,
        in_progress=in_progress,
        solved=solved,
        service_level=service_level
    )
# नई शिकायत जोड़ने के लिए
@app.route("/add", methods=["POST"])
def add_complaint():
    if "user_id" not in session:
        return redirect(url_for("login"))

    user_id = session.get("user_id")
    name = session.get("user_name")  # <-- Ab sirf login session wala asli naam lega
    category = request.form["category"]
    description = request.form.get("description", "")
    location = request.form.get("location", "")
    created_at = datetime.now().strftime("%d %b, %Y, %I:%M %p")
    image_filename = None
    if 'image' in request.files:
        file = request.files['image']
        if file and file.filename != '':
            image_filename = secure_filename(file.filename)
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], image_filename))


    conn = get_db()
    conn.execute(
        "INSERT INTO complaints (user_id, name, category, description, location, image, status, created_at) VALUES (?, ?, ?, ?, ?, ?, 'Open', ?)", 
        (user_id, name, category, description, location, image_filename, created_at)
    )
    conn.commit()
    conn.close()
    return redirect(url_for("dashboard"))

# स्टेटस बदलने के लिए (केवल Admin कर सकता है)
@app.route("/update/<int:id>/<status>")
def update_status(id, status):
    if session.get("role") != "admin":
        return "Unauthorized: केवल Admin शिकायत का स्टेटस बदल सकता है!", 403

    conn = get_db()
    
    # अगर डेटाबेस में closed_at कॉलम नहीं बना है, तो यह लाइन उसे अपने आप बना देगी (एरर नहीं आएगा)
    try:
        conn.execute("ALTER TABLE complaints ADD COLUMN closed_at TEXT")
        conn.commit()
    except Exception:
        pass

    # अगर स्टेटस Closed किया जा रहा है, तो मौजूदा समय भी साथ में सेव होगा
    if status == "Closed":
        closed_time = datetime.now().strftime("%d %b, %Y, %I:%M %p")
        conn.execute("UPDATE complaints SET status = ?, closed_at = ? WHERE id = ?", (status, closed_time, id))
    else:
        # अगर वापस Open या In Progress किया जाए, तो क्लोजिंग टाइम और solved_by हट जाएगा
        conn.execute("UPDATE complaints SET status = ?, closed_at = NULL, solved_by = NULL WHERE id = ?", (status, id))

    conn.commit()
    conn.close()
    return redirect(url_for("dashboard"))


# ==================== Solve Complaint With Name ====================
@app.route("/solve-complaint", methods=["POST"])
def solve_complaint():
    if session.get("role") != "admin":
        return "Unauthorized: केवल Admin शिकायत का स्टेटस बदल सकता है!", 403

    complaint_id = request.form["complaint_id"]
    solved_by = request.form["solved_by"].strip()
    closed_time = datetime.now().strftime("%d %b, %Y, %I:%M %p")

    conn = get_db()
    conn.execute(
        "UPDATE complaints SET status = 'Closed', closed_at = ?, solved_by = ? WHERE id = ?",
        (closed_time, solved_by, complaint_id)
    )
    conn.commit()
    conn.close()
    return redirect(url_for("dashboard"))

# शिकायत हटाने के लिए (केवल Admin)
@app.route("/delete/<int:id>")
def delete_complaint(id):
    if session.get("role") != "admin":
        return "Unauthorized: केवल Admin हटा सकता है!", 403

    conn = get_db()
    conn.execute("DELETE FROM complaints WHERE id = ?", (id,))
    conn.commit()
    conn.close()
    return redirect(url_for("dashboard"))

if __name__ == "__main__":
    init_db()
    if not os.environ.get("WERKZEUG_RUN_MAIN"):
        webbrowser.open_new("http://127.0.0.1:5000")
    app.run(debug=True)