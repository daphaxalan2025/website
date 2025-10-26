from flask import Flask, render_template, request, redirect, url_for, flash, session, send_from_directory
import sqlite3, os
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from datetime import datetime

app = Flask(__name__)
app.secret_key = 'secretkey123'
app.config['UPLOAD_FOLDER'] = 'uploads'
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

DB_NAME = 'violation.db'


# ---------- DATABASE ----------
def init_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    # USERS TABLE
    c.execute('''CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    age INTEGER,
                    gender TEXT,
                    address TEXT,
                    role TEXT NOT NULL,
                    email TEXT UNIQUE NOT NULL,
                    password TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )''')
    # REPORTS TABLE
    c.execute('''CREATE TABLE IF NOT EXISTS reports (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    complainant TEXT,
                    violator TEXT,
                    witness TEXT,
                    violation_type TEXT,
                    location TEXT,
                    date_time TEXT,
                    description TEXT,
                    evidence_filename TEXT,
                    status TEXT DEFAULT 'Pending'
                )''')
    conn.commit()
    conn.close()

init_db()


# ---------- ROUTES ----------
@app.route('/')
def index():
    return render_template('index.html', title="Home", active_tab='home')


@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        flash("Please log in first.", "error")
        return redirect(url_for('login'))
    return render_template('dashboard.html', title="Dashboard", active_tab='dashboard')


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form['name']
        age = request.form.get('age')
        gender = request.form.get('gender')
        address = request.form['address']
        role = request.form['role']
        email = request.form['email']
        password = generate_password_hash(request.form['password'])

        # Address validation
        if 'dalhia' not in address.lower():
            flash("Registration restricted to Dalhia residents only.", "error")
            return redirect(url_for('register'))

        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        try:
            c.execute("INSERT INTO users (name, age, gender, address, role, email, password) VALUES (?, ?, ?, ?, ?, ?, ?)",
                      (name, age, gender, address, role, email, password))
            conn.commit()
            flash("Registration successful! You can now log in.", "success")
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            flash("Email already registered.", "error")
        finally:
            conn.close()

    return render_template('register.html', title="Register", active_tab='register')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']

        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        c.execute("SELECT id, name, role, password FROM users WHERE email = ?", (email,))
        user = c.fetchone()
        conn.close()

        if user and check_password_hash(user[3], password):
            session['user_id'], session['user_name'], session['user_role'] = user[0], user[1], user[2]
            flash("Logged in successfully!", "success")
            return redirect(url_for('dashboard'))
        else:
            flash("Invalid email or password.", "error")

    return render_template('login.html', title="Login", active_tab='login')


@app.route('/logout')
def logout():
    session.clear()
    flash("You have logged out.", "success")
    return redirect(url_for('index'))


@app.route('/addreport', methods=['GET', 'POST'])
def report_violation():
    if 'user_id' not in session:
        flash("Please log in first.", "error")
        return redirect(url_for('login'))

    if request.method == 'POST':
        violator = request.form.get('violator')
        witness = request.form.get('witness')
        violation_type = request.form.get('violation_type')
        location = request.form.get('location')
        date_time = request.form.get('date_time')
        description = request.form.get('description')
        complainant = session.get('user_name')

        evidence_filename = None
        if 'evidence' in request.files and request.files['evidence'].filename != '':
            file = request.files['evidence']
            evidence_filename = secure_filename(file.filename)
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], evidence_filename))

        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        c.execute('''INSERT INTO reports 
                     (complainant, violator, witness, violation_type, location, date_time, description, evidence_filename)
                     VALUES (?, ?, ?, ?, ?, ?, ?, ?)''',
                  (complainant, violator, witness, violation_type, location, date_time, description, evidence_filename))
        conn.commit()
        conn.close()

        flash("Report submitted successfully!", "success")
        return redirect(url_for('view_reports'))

    return render_template('addreport.html', title="Report Violation", active_tab='report')


@app.route('/view_reports')
def view_reports():
    if 'user_id' not in session:
        flash("Please log in first.", "error")
        return redirect(url_for('login'))

    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT * FROM reports")
    reports = [dict(id=row[0], complainant=row[1], violator=row[2], witness=row[3],
                    violation_type=row[4], location=row[5], date_time=row[6],
                    description=row[7], evidence_filename=row[8], status=row[9]) for row in c.fetchall()]
    conn.close()

    return render_template('view_reports.html', title="View Reports", active_tab='reports', reports=reports)


@app.route('/update_report/<int:report_id>', methods=['GET', 'POST'])
def update_report(report_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))

    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()

    if request.method == 'POST':
        status = request.form.get('status')
        description = request.form.get('description')
        c.execute("UPDATE reports SET status=?, description=? WHERE id=?", (status, description, report_id))
        conn.commit()
        conn.close()
        flash("Report updated successfully!", "success")
        return redirect(url_for('view_reports'))

    c.execute("SELECT * FROM reports WHERE id=?", (report_id,))
    row = c.fetchone()
    conn.close()
    if not row:
        flash("Report not found.", "error")
        return redirect(url_for('view_reports'))

    report = dict(id=row[0], complainant=row[1], violator=row[2], witness=row[3],
                  violation_type=row[4], location=row[5], date_time=row[6],
                  description=row[7], evidence_filename=row[8], status=row[9])
    return render_template('update_report.html', title="Update Report", report=report, active_tab='update')


@app.route('/delete_report/<int:report_id>', methods=['POST'])
def delete_report(report_id):
    if session.get('user_role') != 'president':
        flash("Access denied.", "error")
        return redirect(url_for('view_reports'))

    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("DELETE FROM reports WHERE id=?", (report_id,))
    conn.commit()
    conn.close()
    flash("Report deleted successfully.", "success")
    return redirect(url_for('view_reports'))


@app.route('/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)


@app.route('/profile')
def profile():
    if 'user_id' not in session:
        flash("Please log in first.", "error")
        return redirect(url_for('login'))

    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT name, age, gender, address, role, email, created_at FROM users WHERE id=?", (session['user_id'],))
    user_data = c.fetchone()
    conn.close()

    user = dict(name=user_data[0], age=user_data[1], gender=user_data[2],
                address=user_data[3], role=user_data[4],
                email=user_data[5], created_at=user_data[6])
    return render_template('profile.html', title="Profile", user=user, active_tab='profile')


@app.route('/about')
def about():
    return render_template('about.html', title="About", active_tab='about')


if __name__ == '__main__':
    app.run(debug=True)
