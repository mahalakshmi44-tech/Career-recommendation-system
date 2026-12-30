"""Technical skill assessment engine, backend evaluation, and skill profile builder."""

from __future__ import annotations

import random
from database import db
from models import (
    Assessment,
    AssessmentQuestion,
    AssessmentScore,
    CandidateAnswer,
    CandidateProfile,
    CandidateSkill,
    Question,
    Skill,
)
from models.user import utcnow
from data.skills_catalog import CORE_ML_FEATURES


def get_candidate_skill_availability(user_id: int) -> tuple[list[dict], list[dict]]:
    """Split candidate confirmed/resume skills into assessable (have questions) and unavailable."""
    selected = (
        CandidateSkill.query.filter(
            CandidateSkill.user_id == user_id,
            db.or_(CandidateSkill.is_confirmed.is_(True), CandidateSkill.source == "resume"),
        )
        .join(Skill, CandidateSkill.skill_id == Skill.id)
        .order_by(Skill.is_core_ml_feature.desc(), Skill.name.asc())
        .all()
    )
    available = []
    unavailable = []
    for cs in selected:
        q_count = Question.query.filter_by(skill_id=cs.skill_id).count()
        item = {
            "candidate_skill": cs,
            "skill": cs.skill,
            "question_count": q_count,
            "latest_score": cs.latest_score,
        }
        if q_count > 0:
            available.append(item)
        else:
            unavailable.append(item)
    return available, unavailable


def create_assessment_for_skills(
    user_id: int, skill_ids: list[int], questions_per_skill: int = 10
) -> tuple[Assessment | None, list[str]]:
    """Create a backend-backed assessment strictly for the selected skills that have questions."""
    if not skill_ids:
        return None, ["No skills were selected for assessment."]

    unique_ids = list(dict.fromkeys(skill_ids))
    chosen_questions = []
    skipped_messages = []

    for sid in unique_ids:
        skill = db.session.get(Skill, sid)
        if not skill:
            continue
        q_rows = Question.query.filter_by(skill_id=sid).all()
        if not q_rows:
            skipped_messages.append(
                f"Questions are currently unavailable for '{skill.name}'."
            )
            continue
        sample_size = min(len(q_rows), questions_per_skill)
        picked = random.sample(q_rows, sample_size)
        for q in picked:
            chosen_questions.append((sid, q.id))

    if not chosen_questions:
        return None, skipped_messages or ["No questions available for the selected skills."]

    assessment = Assessment(
        user_id=user_id,
        status="in_progress",
        total_questions=len(chosen_questions),
        total_correct=0,
        overall_score=None,
    )
    db.session.add(assessment)
    db.session.flush()

    for order, (sid, qid) in enumerate(chosen_questions, start=1):
        db.session.add(
            AssessmentQuestion(
                assessment_id=assessment.id,
                question_id=qid,
                skill_id=sid,
                display_order=order,
            )
        )
    db.session.commit()
    return assessment, skipped_messages


def evaluate_assessment(assessment: Assessment, submitted_answers: dict[int, str]) -> dict:
    """Grade answers strictly on the backend and update skill-wise scores.

    Score formula: (Correct Answers / Total Questions) * 100
    """
    if assessment.status == "completed":
        return {"already_completed": True, "overall_score": assessment.overall_score}

    a_questions = (
        AssessmentQuestion.query.filter_by(assessment_id=assessment.id)
        .order_by(AssessmentQuestion.display_order.asc())
        .all()
    )

    by_skill: dict[int, dict] = {}
    total_correct = 0
    total_questions = len(a_questions)

    for aq in a_questions:
        q = aq.question
        raw_choice = (submitted_answers.get(q.id) or "").strip().upper()
        selected_opt = raw_choice if raw_choice in {"A", "B", "C", "D"} else None
        is_correct = selected_opt == q.correct_answer.upper()
        if is_correct:
            total_correct += 1

        existing_ans = CandidateAnswer.query.filter_by(
            assessment_id=assessment.id, question_id=q.id
        ).first()
        if existing_ans:
            existing_ans.selected_option = selected_opt
            existing_ans.is_correct = is_correct
            existing_ans.answered_at = utcnow()
        else:
            db.session.add(
                CandidateAnswer(
                    assessment_id=assessment.id,
                    question_id=q.id,
                    user_id=assessment.user_id,
                    selected_option=selected_opt,
                    is_correct=is_correct,
                )
            )

        bucket = by_skill.setdefault(aq.skill_id, {"total": 0, "correct": 0})
        bucket["total"] += 1
        if is_correct:
            bucket["correct"] += 1

    now = utcnow()
    skill_results = []
    for sid, counts in by_skill.items():
        tot = counts["total"]
        cor = counts["correct"]
        inc = tot - cor
        pct = round((cor / tot) * 100.0, 2) if tot > 0 else 0.0

        db.session.add(
            AssessmentScore(
                assessment_id=assessment.id,
                user_id=assessment.user_id,
                skill_id=sid,
                total_questions=tot,
                correct_answers=cor,
                incorrect_answers=inc,
                score_percentage=pct,
            )
        )

        # Update candidate_skills latest_score (actual 0.0 is stored faithfully as 0.0!)
        cs = CandidateSkill.query.filter_by(user_id=assessment.user_id, skill_id=sid).first()
        if cs:
            cs.latest_score = pct
            cs.last_assessed_at = now
        else:
            db.session.add(
                CandidateSkill(
                    user_id=assessment.user_id,
                    skill_id=sid,
                    source="manual",
                    is_confirmed=True,
                    latest_score=pct,
                    last_assessed_at=now,
                )
            )
        skill_results.append({"skill_id": sid, "score_percentage": pct, "correct": cor, "total": tot})

    overall_pct = round((total_correct / total_questions) * 100.0, 2) if total_questions > 0 else 0.0
    assessment.total_questions = total_questions
    assessment.total_correct = total_correct
    assessment.overall_score = overall_pct
    assessment.status = "completed"
    assessment.completed_at = now

    db.session.commit()
    rebuild_candidate_skill_profile_snapshot(assessment.user_id)
    return {
        "already_completed": False,
        "overall_score": overall_pct,
        "total_correct": total_correct,
        "total_questions": total_questions,
        "skill_results": skill_results,
    }


def get_candidate_core_skill_vector(user_id: int) -> dict[str, float | None]:
    """Return consistent numerical feature dictionary across CORE_ML_FEATURES.

    CRITICAL: Unassessed skills are represented as None (NOT 0.0!).
    """
    vector: dict[str, float | None] = {col: None for col in CORE_ML_FEATURES}
    rows = CandidateSkill.query.filter_by(user_id=user_id).all()
    for cs in rows:
        if cs.skill.name in vector:
            vector[cs.skill.name] = float(cs.latest_score) if cs.latest_score is not None else None
    return vector


def rebuild_candidate_skill_profile_snapshot(user_id: int) -> dict:
    """Persist structured numerical skill profile JSON distinguishing unassessed vs zero scores."""
    core_vector = get_candidate_core_skill_vector(user_id)
    all_skills = {}
    for cs in CandidateSkill.query.filter_by(user_id=user_id, is_confirmed=True).all():
        all_skills[cs.skill.name] = {
            "category": cs.skill.category,
            "score": float(cs.latest_score) if cs.latest_score is not None else None,
            "status": "assessed" if cs.latest_score is not None else "unassessed",
            "source": cs.source,
        }

    snapshot = {
        "core_features": core_vector,
        "all_confirmed_skills": all_skills,
        "assessed_count": sum(1 for v in all_skills.values() if v["status"] == "assessed"),
        "unassessed_count": sum(1 for v in all_skills.values() if v["status"] == "unassessed"),
        "updated_at": utcnow().isoformat(),
    }

    profile = CandidateProfile.query.filter_by(user_id=user_id).first()
    if profile:
        profile.skill_profile_json = snapshot
        db.session.commit()
    return snapshot
