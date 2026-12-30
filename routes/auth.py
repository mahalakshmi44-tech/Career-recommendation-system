import re
from datetime import datetime
from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user
from email_validator import EmailNotValidError, validate_email

from database import db
from models import CandidateProfile, User

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/")
def landing():
    return render_template("landing.html")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("career.dashboard"))

    if request.method == "POST":
        full_name = (request.form.get("full_name") or "").strip()
        email_raw = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        confirm_password = request.form.get("confirm_password") or ""
        qualification = (request.form.get("qualification") or "").strip()
        department = (request.form.get("department") or "").strip()
        grad_year_raw = (request.form.get("graduation_year") or "").strip()

        errors = []
        if len(full_name) < 2:
            errors.append("Please enter your full name (at least 2 characters).")

        try:
            email_info = validate_email(email_raw, check_deliverability=False)
            email = email_info.normalized.lower()
        except EmailNotValidError:
            errors.append("Please enter a valid email address.")
            email = email_raw

        if len(password) < 6:
            errors.append("Password must be at least 6 characters long.")
        if password != confirm_password:
            errors.append("Password and confirm password do not match.")
        if not qualification:
            errors.append("Please enter your qualification.")
        if not department:
            errors.append("Please enter your department or major.")

        current_year = datetime.now().year
        try:
            graduation_year = int(grad_year_raw)
            if graduation_year < 1990 or graduation_year > current_year + 6:
                errors.append(f"Graduation year must be between 1990 and {current_year + 6}.")
        except ValueError:
            errors.append("Please enter a valid graduation year.")
            graduation_year = current_year

        if email and User.query.filter_by(email=email).first():
            errors.append("An account with this email already exists. Please log in instead.")

        if errors:
            for err in errors:
                flash(err, "danger")
            return render_template("register.html", form_data=request.form), 400

        user = User(
            full_name=full_name,
            email=email,
            qualification=qualification,
            department=department,
            graduation_year=graduation_year,
        )
        user.set_password(password)
        db.session.add(user)
        db.session.flush()

        profile = CandidateProfile(user_id=user.id)
        db.session.add(profile)
        db.session.commit()

        login_user(user)
        flash("Account created successfully! Welcome to your Career Recommendation Dashboard.", "success")
        return redirect(url_for("career.dashboard"))

    return render_template("register.html", form_data={})


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("career.dashboard"))

    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        remember = request.form.get("remember") == "on"

        user = User.query.filter_by(email=email).first()
        if not user or not user.check_password(password):
            flash("Invalid email or password.", "danger")
            return render_template("login.html", email=email), 401

        login_user(user, remember=remember)
        flash(f"Welcome back, {user.full_name}!", "success")
        next_page = request.args.get("next")
        if next_page and next_page.startswith("/") and not next_page.startswith("//"):
            return redirect(next_page)
        return redirect(url_for("career.dashboard"))

    return render_template("login.html", email="")


@auth_bp.route("/logout", methods=["POST", "GET"])
@login_required
def logout():
    logout_user()
    flash("You have been logged out safely.", "info")
    return redirect(url_for("auth.landing"))


@auth_bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    prof = current_user.profile
    if not prof:
        prof = CandidateProfile(user_id=current_user.id)
        db.session.add(prof)
        db.session.commit()

    if request.method == "POST":
        full_name = (request.form.get("full_name") or "").strip()
        qualification = (request.form.get("qualification") or "").strip()
        department = (request.form.get("department") or "").strip()
        grad_year_raw = (request.form.get("graduation_year") or "").strip()

        if len(full_name) < 2:
            flash("Full name must be at least 2 characters.", "danger")
            return render_template("profile.html", profile=prof), 400
        try:
            grad_year = int(grad_year_raw)
            if grad_year < 1990 or grad_year > datetime.now().year + 6:
                raise ValueError()
        except ValueError:
            flash("Please provide a valid graduation year.", "danger")
            return render_template("profile.html", profile=prof), 400

        current_user.full_name = full_name
        current_user.qualification = qualification or current_user.qualification
        current_user.department = department or current_user.department
        current_user.graduation_year = grad_year

        prof.phone = (request.form.get("phone") or "").strip()[:30] or None
        prof.location = (request.form.get("location") or "").strip()[:120] or None
        prof.headline = (request.form.get("headline") or "").strip()[:200] or None
        prof.bio = (request.form.get("bio") or "").strip() or None
        prof.linkedin_url = _clean_url(request.form.get("linkedin_url"))
        prof.github_url = _clean_url(request.form.get("github_url"))
        prof.education_summary = (request.form.get("education_summary") or "").strip() or None
        prof.projects_summary = (request.form.get("projects_summary") or "").strip() or None
        prof.internships_summary = (request.form.get("internships_summary") or "").strip() or None

        db.session.commit()
        flash("Candidate profile updated successfully.", "success")
        return redirect(url_for("auth.profile"))

    return render_template("profile.html", profile=prof)


def _clean_url(raw: str | None) -> str | None:
    if not raw:
        return None
    val = raw.strip()[:255]
    if not val:
        return None
    if re.match(r"^https?://", val, re.IGNORECASE):
        return val
    return None
