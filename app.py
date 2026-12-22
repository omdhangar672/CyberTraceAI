
import os
from pathlib import Path
from functools import wraps

from flask import (
    Flask, render_template, redirect,
    url_for, request, flash, abort
)

from flask_login import (
    LoginManager, login_user, logout_user,
    login_required, current_user
)

from flask_wtf.csrf import CSRFProtect
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from werkzeug.middleware.proxy_fix import ProxyFix
from dotenv import load_dotenv

from models import db
from models.user import User
from models.case import Case

BASE_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / ".env")

def create_app():

    app = Flask(__name__)

    app.config["SECRET_KEY"] = os.getenv("SECRET_KEY")

    if not app.config["SECRET_KEY"]:
        raise RuntimeError("SECRET_KEY is missing from .env")

    app.config["SQLALCHEMY_DATABASE_URI"] = (
        "sqlite:///" + str(BASE_DIR / "instance" / "cybertrace.db")
    )

    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    app.config["SESSION_COOKIE_SECURE"] = False

    app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024

    (BASE_DIR / "instance").mkdir(exist_ok=True)

    db.init_app(app)

    login_manager = LoginManager()
    login_manager.init_app(app)

    login_manager.login_view = "login"
    login_manager.login_message = "Please log in to access this page."

    csrf = CSRFProtect(app)

    @login_manager.user_loader
    def load_user(user_id):

        try:
            return db.session.get(User, int(user_id))
        except (ValueError, TypeError):
            return None

    # -------------------------
    # HOME PAGE
    # -------------------------

    @app.route("/")
    def index():

        if current_user.is_authenticated:
            return redirect(url_for("dashboard"))

        return render_template("index.html")

    # -------------------------
    # REGISTER
    # -------------------------

    @app.route("/register", methods=["GET", "POST"])
    def register():

        if current_user.is_authenticated:
            return redirect(url_for("dashboard"))

        if request.method == "POST":

            username = request.form.get("username", "").strip()
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")
            confirm_password = request.form.get("confirm_password", "")

            if not username or not email or not password:
                flash("Please fill in all required fields.", "danger")
                return render_template("register.html")

            if len(username) < 3 or len(username) > 50:
                flash("Username must be between 3 and 50 characters.", "danger")
                return render_template("register.html")

            if len(password) < 12:
                flash("Password must contain at least 12 characters.", "danger")
                return render_template("register.html")

            if password != confirm_password:
                flash("Passwords do not match.", "danger")
                return render_template("register.html")

            if User.query.filter(
                func.lower(User.username) == username.lower()
            ).first():

                flash("Username already exists.", "danger")
                return render_template("register.html")

            if User.query.filter_by(email=email).first():

                flash("Email already registered.", "danger")
                return render_template("register.html")

            user = User(
                username=username,
                email=email
            )

            user.set_password(password)

            try:
                db.session.add(user)
                db.session.commit()

            except IntegrityError:
                db.session.rollback()
                flash("Username or email already exists.", "danger")
                return render_template("register.html")

            flash("Account created successfully. Please log in.", "success")

            return redirect(url_for("login"))

        return render_template("register.html")

    # -------------------------
    # LOGIN
    # -------------------------

    @app.route("/login", methods=["GET", "POST"])
    def login():

        if current_user.is_authenticated:
            return redirect(url_for("dashboard"))

        if request.method == "POST":

            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")

            user = User.query.filter_by(email=email).first()

            if user and user.check_password(password):

                login_user(user)

                flash("Welcome back!", "success")

                next_page = request.args.get("next")

                # Prevent external redirect attacks.
                if (
                    next_page
                    and next_page.startswith("/")
                    and not next_page.startswith("//")
                    and "\\" not in next_page
                ):
                    return redirect(next_page)

                return redirect(url_for("dashboard"))

            flash("Invalid email or password.", "danger")

        return render_template("login.html")

    # -------------------------
    # LOGOUT
    # -------------------------

    @app.route("/logout", methods=["POST"])
    @login_required
    def logout():

        logout_user()

        flash("You have been logged out.", "success")

        return redirect(url_for("login"))

    # -------------------------
    # DASHBOARD
    # -------------------------

    @app.route("/dashboard")
    @login_required
    def dashboard():

        user_cases = Case.query.filter_by(
            user_id=current_user.id
        )

        total_cases = user_cases.count()

        open_cases = user_cases.filter_by(
            status="Open"
        ).count()

        progress_cases = user_cases.filter_by(
            status="In Progress"
        ).count()

        closed_cases = user_cases.filter_by(
            status="Closed"
        ).count()

        recent_cases = user_cases.order_by(
            Case.created_at.desc()
        ).limit(5).all()

        return render_template(
            "dashboard.html",
            total_cases=total_cases,
            open_cases=open_cases,
            progress_cases=progress_cases,
            closed_cases=closed_cases,
            recent_cases=recent_cases
        )

    # -------------------------
    # CREATE INVESTIGATION CASE
    # -------------------------

    @app.route("/cases/new", methods=["GET", "POST"])
    @login_required
    def new_case():

        if request.method == "POST":

            title = request.form.get("title", "").strip()
            description = request.form.get("description", "").strip()
            severity = request.form.get("severity", "")

            allowed_severities = [
                "Low", "Medium", "High", "Critical"
            ]

            if not title or not description:
                flash("Title and description are required.", "danger")
                return render_template("new_case.html")

            if len(title) > 150:
                flash("Title must not exceed 150 characters.", "danger")
                return render_template("new_case.html")

            if severity not in allowed_severities:
                flash("Invalid severity selected.", "danger")
                return render_template("new_case.html")

            case = Case(
                title=title,
                description=description,
                severity=severity,
                status="Open",
                user_id=current_user.id
            )

            db.session.add(case)
            db.session.commit()

            flash("Investigation case created successfully.", "success")

            return redirect(
                url_for("case_detail", case_id=case.id)
            )

        return render_template("new_case.html")

    # -------------------------
    # CASE DETAILS
    # -------------------------

    @app.route("/cases/<int:case_id>")
    @login_required
    def case_detail(case_id):

        case = Case.query.filter_by(
            id=case_id,
            user_id=current_user.id
        ).first_or_404()

        return render_template(
            "case_detail.html",
            case=case
        )

    # -------------------------
    # UPDATE CASE STATUS
    # -------------------------

    @app.route("/cases/<int:case_id>/status", methods=["POST"])
    @login_required
    def update_case_status(case_id):

        case = Case.query.filter_by(
            id=case_id,
            user_id=current_user.id
        ).first_or_404()

        new_status = request.form.get("status")

        allowed_statuses = [
            "Open",
            "In Progress",
            "Closed"
        ]

        if new_status not in allowed_statuses:
            abort(400, description="Invalid case status.")

        case.status = new_status

        db.session.commit()

        flash("Case status updated successfully.", "success")

        return redirect(
            url_for("case_detail", case_id=case.id)
        )

    # -------------------------
    # API HEALTH CHECK
    # -------------------------

    @app.route("/health")
    def health():

        return {
            "application": "CyberTrace AI",
            "status": "healthy"
        }

    # -------------------------
    # ERROR HANDLERS
    # -------------------------

    @app.errorhandler(404)
    def not_found(error):

        return render_template("404.html"), 404

    return app

app = create_app()

if __name__ == "__main__":

    with app.app_context():
        db.create_all()

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=True
    )