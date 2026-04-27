from flask import Flask, render_template, request, redirect, url_for, flash, session
import boto3
import os
from datetime import datetime
from dotenv import load_dotenv
from monitor import check_lab_instances

# Load environment variables
load_dotenv()

app = Flask(__name__)
app.secret_key = "lab-monitor-secret-key"

# AWS Config
AWS_REGION = os.getenv("AWS_REGION", "ap-south-1")
SCHEDULE_TABLE = os.getenv("SCHEDULE_TABLE", "StudentSchedules")
LOG_TABLE = os.getenv("LOG_TABLE", "LabMonitorLogs")
USER_TABLE = os.getenv("USER_TABLE", "StudentUsers")

# AWS Clients
dynamodb = boto3.resource("dynamodb", region_name=AWS_REGION)

schedule_table = dynamodb.Table(SCHEDULE_TABLE)
log_table = dynamodb.Table(LOG_TABLE)
user_table = dynamodb.Table(USER_TABLE)


# ---------------- HOME ----------------
@app.route("/")
def index():
    return render_template("index.html")


# ---------------- REGISTER ----------------
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        try:
            user_table.put_item(
                Item={
                    "email": request.form["email"],
                    "student_id": request.form["student_id"],
                    "name": request.form["name"],
                    "password": request.form["password"],
                    "branch": request.form["branch"],
                    "year": request.form["year"],
                    "created_at": datetime.now().isoformat()
                }
            )
            flash("Registration successful!")
            return redirect(url_for("login"))

        except Exception as e:
            flash(f"Error: {e}")

    return render_template("register.html")


# ---------------- LOGIN ----------------
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        try:
            email = request.form["email"]
            password = request.form["password"]

            response = user_table.get_item(Key={"email": email})
            user = response.get("Item")

            if user and user["password"] == password:
                session["user"] = user["name"]
                session["email"] = user["email"]
                return redirect(url_for("dashboard"))
            else:
                flash("Invalid credentials")

        except Exception as e:
            flash(f"Error: {e}")

    return render_template("login.html")


# ---------------- LOGOUT ----------------
@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# ---------------- DASHBOARD ----------------
@app.route("/dashboard")
def dashboard():
    try:
        response = schedule_table.scan()
        schedules = response.get("Items", [])
    except Exception as e:
        flash(f"Error loading data: {e}")
        schedules = []

    return render_template("dashboard.html", schedules=schedules)


# ---------------- ADD SCHEDULE ----------------
@app.route("/add-schedule", methods=["GET", "POST"])
def add_schedule():
    if request.method == "POST":
        try:
            schedule_table.put_item(
                Item={
                    "student_id": request.form["student_id"],
                    "student_name": request.form["student_name"],
                    "email": request.form["email"],
                    "instance_id": request.form["instance_id"],
                    "start_hour": int(request.form["start_hour"]),
                    "end_hour": int(request.form["end_hour"]),
                    "professor_email": request.form["professor_email"],
                    "created_at": datetime.now().isoformat()
                }
            )
            flash("Schedule added successfully")
            return redirect(url_for("dashboard"))

        except Exception as e:
            flash(f"Error: {e}")

    return render_template("add_schedule.html")


# ---------------- STUDENT DETAILS ----------------
@app.route("/student-details")
def student_details():
    try:
        response = user_table.scan()
        students = response.get("Items", [])
    except Exception as e:
        flash(f"Error: {e}")
        students = []

    return render_template("student_details.html", students=students)


# ---------------- RUN MONITOR ----------------
@app.route("/run-monitor")
def run_monitor():
    result = check_lab_instances()
    flash(result)
    return redirect(url_for("dashboard"))


# ---------------- LOGS ----------------
@app.route("/logs")
def logs():
    try:
        response = log_table.scan()
        logs_data = response.get("Items", [])
        logs_data = sorted(logs_data, key=lambda x: x.get("timestamp", ""), reverse=True)
    except Exception as e:
        flash(f"Error: {e}")
        logs_data = []

    return render_template("logs.html", logs=logs_data)


# ---------------- RUN APP ----------------
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)