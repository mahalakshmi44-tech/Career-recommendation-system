from flask import Blueprint, abort, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from database import db
from models import CandidateSkill, Question, Skill
from services.llm_question_service import generate_questions_for_skill, is_llm_configured
from services.skill_service import add_skill_to_candidate, search_skills

skills_bp = Blueprint("skills", __name__)


@skills_bp.route("/skills/confirm", methods=["GET", "POST"])
@login_required
def confirm():
    if request.method == "POST":
        action = request.form.get("action", "confirm_selected")
        if action == "confirm_selected":
            confirmed_ids = {int(v) for v in request.form.getlist("skill_ids") if v.isdigit()}
            candidate_skills = CandidateSkill.query.filter_by(user_id=current_user.id).all()
            for cs in candidate_skills:
                if cs.source == "resume":
                    if cs.id in confirmed_ids:
                        cs.is_confirmed = True
                        cs.is_selected_for_assessment = True
                    else:
                        db.session.delete(cs)
                elif cs.id in confirmed_ids:
                    cs.is_confirmed = True
            db.session.commit()
            flash("Your skills have been confirmed. You can now add more skills or start your assessment.", "success")
            return redirect(url_for("skills.select"))

    resume_skills = (
        CandidateSkill.query.filter_by(user_id=current_user.id, source="resume")
        .join(Skill, CandidateSkill.skill_id == Skill.id)
        .order_by(Skill.category.asc(), Skill.name.asc())
        .all()
    )
    manual_skills = (
        CandidateSkill.query.filter_by(user_id=current_user.id, source="manual")
        .join(Skill, CandidateSkill.skill_id == Skill.id)
        .order_by(Skill.category.asc(), Skill.name.asc())
        .all()
    )
    return render_template(
        "skills_confirm.html",
        resume_skills=resume_skills,
        manual_skills=manual_skills,
    )


@skills_bp.route("/skills/select")
@login_required
def select():
    selected = (
        CandidateSkill.query.filter_by(user_id=current_user.id, is_confirmed=True)
        .join(Skill, CandidateSkill.skill_id == Skill.id)
        .order_by(Skill.is_core_ml_feature.desc(), Skill.category.asc(), Skill.name.asc())
        .all()
    )
    rows = []
    for cs in selected:
        q_count = Question.query.filter_by(skill_id=cs.skill_id).count()
        rows.append({
            "cs": cs,
            "skill": cs.skill,
            "question_count": q_count,
        })

    catalog_skills = (
        Skill.query.order_by(Skill.is_core_ml_feature.desc(), Skill.name.asc()).all()
    )
    catalog_info = [
        {
            "id": sk.id,
            "name": sk.name,
            "category": sk.category,
            "is_core": sk.is_core_ml_feature,
            "question_count": Question.query.filter_by(skill_id=sk.id).count(),
        }
        for sk in catalog_skills
    ]
    return render_template(
        "skills_select.html",
        skill_rows=rows,
        catalog_skills=catalog_info,
        llm_configured=is_llm_configured(),
    )


@skills_bp.route("/api/skills/search")
@login_required
def api_search():
    q = request.args.get("q", "")
    return jsonify({"skills": search_skills(q, limit=15)})


@skills_bp.route("/api/skills/add", methods=["POST"])
@login_required
def api_add():
    payload = request.get_json(silent=True) or request.form
    raw_name = (payload.get("skill_name") or "").strip()
    try:
        cs, created, skill = add_skill_to_candidate(
            user_id=current_user.id,
            raw_name=raw_name,
            source="manual",
            is_confirmed=True,
            is_selected=True,
        )
    except ValueError as exc:
        if request.is_json:
            return jsonify({"success": False, "error": str(exc)}), 400
        flash(str(exc), "danger")
        return redirect(url_for("skills.select"))

    q_count = Question.query.filter_by(skill_id=skill.id).count()
    msg = (
        f"Added '{skill.name}' to your skills."
        if created
        else f"'{skill.name}' is already in your skill list."
    )
    if q_count == 0:
        msg += " Note: No built-in questions are available for this skill yet."

    if request.is_json:
        return jsonify({
            "success": True,
            "created": created,
            "message": msg,
            "skill": {
                "candidate_skill_id": cs.id,
                "skill_id": skill.id,
                "name": skill.name,
                "category": skill.category,
                "is_core": skill.is_core_ml_feature,
                "question_count": q_count,
                "latest_score": cs.latest_score,
                "source": cs.source,
            },
        })
    flash(msg, "success" if created else "info")
    return redirect(url_for("skills.select"))


@skills_bp.route("/api/skills/<int:cs_id>/remove", methods=["POST"])
@login_required
def api_remove(cs_id: int):
    cs = db.session.get(CandidateSkill, cs_id)
    if not cs or cs.user_id != current_user.id:
        abort(404)
    name = cs.skill.name
    db.session.delete(cs)
    db.session.commit()
    if request.is_json:
        return jsonify({"success": True, "message": f"Removed '{name}'."})
    flash(f"Removed '{name}' from your skill list.", "info")
    return redirect(request.referrer or url_for("skills.select"))


@skills_bp.route("/api/skills/<int:cs_id>/toggle", methods=["POST"])
@login_required
def api_toggle(cs_id: int):
    cs = db.session.get(CandidateSkill, cs_id)
    if not cs or cs.user_id != current_user.id:
        abort(404)
    cs.is_selected_for_assessment = not cs.is_selected_for_assessment
    db.session.commit()
    return jsonify({
        "success": True,
        "is_selected_for_assessment": cs.is_selected_for_assessment,
    })


@skills_bp.route("/api/skills/<int:skill_id>/generate-questions", methods=["POST"])
@login_required
def api_generate_questions(skill_id: int):
    skill = db.session.get(Skill, skill_id)
    if not skill:
        abort(404)
    result = generate_questions_for_skill(skill, count=5)
    status_code = 200 if result["success"] else 400
    if request.is_json:
        return jsonify(result), status_code
    flash(result["message"], "success" if result["success"] else "warning")
    return redirect(url_for("skills.select"))
