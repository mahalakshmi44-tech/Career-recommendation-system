from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from database import db
from models import CandidateProfile, CandidateSkill, Resume, Skill
from services.resume_analyzer import analyze_resume_text
from services.resume_parser import ResumeValidationError, save_resume_file, validate_and_extract_pdf
from services.skill_service import add_skill_to_candidate

resume_bp = Blueprint("resume", __name__)


@resume_bp.route("/resume/upload", methods=["GET", "POST"])
@login_required
def upload():
    resumes = (
        Resume.query.filter_by(user_id=current_user.id)
        .order_by(Resume.uploaded_at.desc())
        .all()
    )

    if request.method == "POST":
        file = request.files.get("resume")
        if not file or not file.filename:
            flash("Please choose a PDF resume file to upload.", "danger")
            return render_template("resume_upload.html", resumes=resumes), 400

        file_bytes = file.read()
        max_bytes = current_app.config["MAX_CONTENT_LENGTH"]

        try:
            extracted = validate_and_extract_pdf(file_bytes, file.filename, max_bytes)
        except ResumeValidationError as exc:
            flash(str(exc), "danger")
            return render_template("resume_upload.html", resumes=resumes), 400

        stored_filename, _ = save_resume_file(file_bytes, current_app.config["UPLOAD_FOLDER"])

        analysis = {}
        if extracted["extraction_status"] == "processed":
            analysis = analyze_resume_text(extracted["extracted_text"])

        resume_rec = Resume(
            user_id=current_user.id,
            original_filename=extracted["safe_filename"],
            stored_filename=stored_filename,
            file_size_bytes=len(file_bytes),
            page_count=extracted["page_count"],
            extracted_text=extracted["extracted_text"],
            analysis_json=analysis,
            extraction_status=extracted["extraction_status"],
            status_message=extracted["status_message"],
        )
        db.session.add(resume_rec)
        db.session.commit()

        # Sync extracted skills as unconfirmed resume suggestions & populate profile summaries
        if analysis:
            for sk_item in analysis.get("skills", []):
                existing_link = (
                    CandidateSkill.query.join(Skill, CandidateSkill.skill_id == Skill.id)
                    .filter(
                        CandidateSkill.user_id == current_user.id,
                        db.func.lower(Skill.name) == sk_item["name"].lower(),
                    )
                    .first()
                )
                if not existing_link:
                    add_skill_to_candidate(
                        user_id=current_user.id,
                        raw_name=sk_item["name"],
                        source="resume",
                        is_confirmed=False,
                        is_selected=True,
                    )

            prof = current_user.profile or CandidateProfile(user_id=current_user.id)
            if not prof.id:
                db.session.add(prof)
            if analysis.get("projects"):
                prof.projects_summary = "\n".join(analysis["projects"][:15])
            if analysis.get("internships"):
                prof.internships_summary = "\n".join(analysis["internships"][:15])
            if analysis.get("education"):
                prof.education_summary = "\n".join(analysis["education"][:10])
            db.session.commit()

        if extracted["extraction_status"] == "needs_ocr":
            flash(extracted["status_message"], "warning")
        else:
            flash(
                f"Resume uploaded and analyzed! Identified {analysis.get('skill_count', 0)} technical skill(s). "
                "Please review and confirm your skills.",
                "success",
            )
        return redirect(url_for("resume.analysis", resume_id=resume_rec.id))

    return render_template("resume_upload.html", resumes=resumes)


@resume_bp.route("/resume/analysis")
@resume_bp.route("/resume/<int:resume_id>/analysis")
@login_required
def analysis(resume_id: int | None = None):
    if resume_id is not None:
        resume_rec = db.session.get(Resume, resume_id)
        if not resume_rec or resume_rec.user_id != current_user.id:
            abort(404)
    else:
        resume_rec = (
            Resume.query.filter_by(user_id=current_user.id)
            .order_by(Resume.uploaded_at.desc())
            .first()
        )

    all_resumes = (
        Resume.query.filter_by(user_id=current_user.id)
        .order_by(Resume.uploaded_at.desc())
        .all()
    )
    return render_template("resume_analysis.html", resume=resume_rec, all_resumes=all_resumes)
