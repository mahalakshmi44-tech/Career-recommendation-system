from collections import defaultdict
from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from database import db
from models import Assessment, AssessmentQuestion, AssessmentScore, CandidateAnswer, CandidateSkill, Question, Skill
from services.assessment_service import (
    create_assessment_for_skills,
    evaluate_assessment,
    get_candidate_skill_availability,
)
from services.recommendation_service import refresh_candidate_insights

assessment_bp = Blueprint("assessment", __name__)


@assessment_bp.route("/assessment")
@login_required
def index():
    available, unavailable = get_candidate_skill_availability(current_user.id)
    unconfirmed_resume = (
        CandidateSkill.query.filter_by(user_id=current_user.id, source="resume", is_confirmed=False)
        .join(Skill, CandidateSkill.skill_id == Skill.id)
        .order_by(Skill.name.asc())
        .all()
    )

    # Also offer built-in core assessable skills directly so a new candidate
    # can start an assessment right away without getting stuck on an empty screen.
    available_ids = {item["skill"].id for item in available}
    quick_core_skills = []
    core_rows = (
        Skill.query.filter_by(is_core_ml_feature=True)
        .order_by(Skill.name.asc())
        .all()
    )
    for sk in core_rows:
        if sk.id not in available_ids:
            q_count = Question.query.filter_by(skill_id=sk.id).count()
            if q_count > 0:
                quick_core_skills.append({
                    "skill": sk,
                    "question_count": q_count,
                })

    past_assessments = (
        Assessment.query.filter_by(user_id=current_user.id, status="completed")
        .order_by(Assessment.completed_at.desc())
        .all()
    )
    in_progress = (
        Assessment.query.filter_by(user_id=current_user.id, status="in_progress")
        .order_by(Assessment.started_at.desc())
        .first()
    )
    return render_template(
        "assessment_index.html",
        available_skills=available,
        unavailable_skills=unavailable,
        quick_core_skills=quick_core_skills,
        unconfirmed_resume=unconfirmed_resume,
        past_assessments=past_assessments,
        in_progress=in_progress,
        questions_per_skill=current_app.config.get("QUESTIONS_PER_SKILL", 5),
    )


@assessment_bp.route("/assessment/start", methods=["POST"])
@login_required
def start():
    skill_ids = [int(v) for v in request.form.getlist("skill_ids") if v.isdigit()]
    if not skill_ids:
        flash("Please select at least one skill with available questions to begin.", "warning")
        return redirect(url_for("assessment.index"))

    # Auto-add/confirm any selected built-in core skill that isn't yet on the candidate's profile
    valid_ids = []
    skipped_msgs = []
    for sid in dict.fromkeys(skill_ids):
        skill = db.session.get(Skill, sid)
        if not skill:
            continue
        q_count = Question.query.filter_by(skill_id=sid).count()
        cs = CandidateSkill.query.filter_by(user_id=current_user.id, skill_id=sid).first()
        if not cs and skill.is_core_ml_feature and q_count > 0:
            cs = CandidateSkill(
                user_id=current_user.id,
                skill_id=sid,
                source="manual",
                is_confirmed=True,
                is_selected_for_assessment=True,
                latest_score=None,
            )
            db.session.add(cs)
            db.session.flush()
        elif cs and not cs.is_confirmed and q_count > 0:
            cs.is_confirmed = True
            cs.is_selected_for_assessment = True

        if q_count == 0:
            skipped_msgs.append(f"Questions are currently unavailable for '{skill.name}'.")
        elif cs:
            valid_ids.append(sid)
    db.session.commit()

    assessment, more_skipped = create_assessment_for_skills(
        user_id=current_user.id,
        skill_ids=valid_ids,
        questions_per_skill=current_app.config.get("QUESTIONS_PER_SKILL", 10),
    )
    for msg in skipped_msgs + more_skipped:
        flash(msg, "warning")

    if not assessment:
        flash("No questions are available for the selected skills yet.", "danger")
        return redirect(url_for("assessment.index"))

    return redirect(url_for("assessment.take", assessment_id=assessment.id))


@assessment_bp.route("/assessment/<int:assessment_id>", methods=["GET", "POST"])
@login_required
def take(assessment_id: int):
    assessment = db.session.get(Assessment, assessment_id)
    if not assessment or assessment.user_id != current_user.id:
        abort(404)

    if assessment.status == "completed":
        return redirect(url_for("assessment.result", assessment_id=assessment.id))

    if request.method == "POST":
        submitted = {}
        for key, val in request.form.items():
            if key.startswith("q_"):
                qid_str = key[2:]
                if qid_str.isdigit():
                    submitted[int(qid_str)] = val

        eval_res = evaluate_assessment(assessment, submitted)
        if not eval_res.get("already_completed"):
            refresh_candidate_insights(current_user.id)
            flash(
                f"Assessment submitted! Overall score: {eval_res['overall_score']:.1f}% "
                f"({eval_res['total_correct']}/{eval_res['total_questions']} correct).",
                "success",
            )
        return redirect(url_for("assessment.result", assessment_id=assessment.id))

    a_questions = (
        AssessmentQuestion.query.filter_by(assessment_id=assessment.id)
        .order_by(AssessmentQuestion.display_order.asc())
        .all()
    )
    # Group by skill WITHOUT exposing correct_answer or explanation to the template
    grouped = defaultdict(list)
    for aq in a_questions:
        grouped[aq.skill.name].append({
            "question_id": aq.question.id,
            "order": aq.display_order,
            "question_text": aq.question.question_text,
            "option_a": aq.question.option_a,
            "option_b": aq.question.option_b,
            "option_c": aq.question.option_c,
            "option_d": aq.question.option_d,
            "difficulty_level": aq.question.difficulty_level,
        })

    return render_template(
        "assessment_take.html",
        assessment=assessment,
        grouped_questions=dict(grouped),
    )


@assessment_bp.route("/assessment/<int:assessment_id>/result")
@login_required
def result(assessment_id: int):
    assessment = db.session.get(Assessment, assessment_id)
    if not assessment or assessment.user_id != current_user.id:
        abort(404)
    if assessment.status != "completed":
        return redirect(url_for("assessment.take", assessment_id=assessment.id))

    scores = (
        AssessmentScore.query.filter_by(assessment_id=assessment.id)
        .order_by(AssessmentScore.score_percentage.desc())
        .all()
    )
    answers = (
        CandidateAnswer.query.filter_by(assessment_id=assessment.id)
        .order_by(CandidateAnswer.id.asc())
        .all()
    )
    return render_template(
        "assessment_result.html",
        assessment=assessment,
        scores=scores,
        answers=answers,
    )
