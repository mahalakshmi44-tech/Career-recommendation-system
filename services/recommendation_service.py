"""Career role mapping, transparent match scoring, skill gap analysis, and learning plans.

NOTE: K-Means groups similar skill profiles; it does NOT directly predict job titles.
This separate module maps candidate assessed skills against developer-prepared job role
requirements in MySQL.
"""

from __future__ import annotations

from flask import current_app
from database import db
from models import (
    CandidateCluster,
    CandidateSkill,
    CareerRecommendation,
    ClusterTrainingHistory,
    JobRole,
    LearningRecommendation,
)
from data.learning_catalog import get_learning_plan
from ml.cluster_assignment import assign_candidate_cluster
from services.assessment_service import get_candidate_core_skill_vector


def refresh_candidate_insights(user_id: int) -> dict:
    """Recompute cluster assignment, career role recommendations, skill gaps, and learning plan."""
    core_vec = get_candidate_core_skill_vector(user_id)
    cluster_res = assign_candidate_cluster(
        skill_scores=core_vec,
        artifacts_dir=current_app.config.get("ML_ARTIFACTS_DIR"),
        min_assessed_skills=current_app.config.get("MIN_CANDIDATE_ASSESSED_SKILLS", 2),
    )

    saved_cluster = None
    if cluster_res.get("assigned"):
        history = ClusterTrainingHistory.query.filter_by(
            model_version=cluster_res["model_version"]
        ).first()
        CandidateCluster.query.filter_by(user_id=user_id).delete()
        saved_cluster = CandidateCluster(
            user_id=user_id,
            training_history_id=history.id if history else None,
            model_version=cluster_res["model_version"],
            cluster_id=cluster_res["cluster_id"],
            cluster_label=cluster_res["cluster_label"],
            cluster_description=cluster_res["cluster_description"],
            distance_to_centroid=cluster_res["distance_to_centroid"],
            strongest_skills_json=cluster_res["strongest_skills"],
            weakest_skills_json=cluster_res["weakest_skills"],
            assessed_features_count=cluster_res["assessed_features_count"],
            imputed_features_json=cluster_res["imputed_features"],
        )
        db.session.add(saved_cluster)

    # Candidate skill lookup (scores stay None when unassessed!)
    skill_score_map: dict[int, float | None] = {}
    candidate_has_skill: set[int] = set()
    for cs in CandidateSkill.query.filter_by(user_id=user_id, is_confirmed=True).all():
        candidate_has_skill.add(cs.skill_id)
        skill_score_map[cs.skill_id] = float(cs.latest_score) if cs.latest_score is not None else None

    roles = JobRole.query.order_by(JobRole.title.asc()).all()
    computed = []

    for role in roles:
        req_links = role.required_skills
        if not req_links:
            continue

        total_weight = sum(r.importance_weight for r in req_links)
        assessed_weight = 0.0
        weighted_score_sum = 0.0

        strong_skills = []
        weak_skills = []
        unassessed_skills = []

        for r in req_links:
            sk_name = r.skill.name
            target = float(r.minimum_target_score)
            score = skill_score_map.get(r.skill_id)

            if score is None:
                unassessed_skills.append({
                    "skill_id": r.skill_id,
                    "skill": sk_name,
                    "target_score": target,
                    "weight": r.importance_weight,
                    "listed_on_profile": r.skill_id in candidate_has_skill,
                })
            else:
                assessed_weight += r.importance_weight
                # Cap normalized contribution at 100 while preserving actual score for display
                weighted_score_sum += min(score, 100.0) * r.importance_weight
                entry = {
                    "skill_id": r.skill_id,
                    "skill": sk_name,
                    "score": round(score, 1),
                    "target_score": target,
                    "weight": r.importance_weight,
                    "gap": round(max(0.0, target - score), 1),
                }
                if score >= target:
                    strong_skills.append(entry)
                else:
                    weak_skills.append(entry)

        coverage_pct = round((assessed_weight / total_weight) * 100.0, 1) if total_weight > 0 else 0.0
        if assessed_weight > 0:
            # Transparent formula: proficiency average over assessed required skills
            # scaled gently by requirement coverage factor (never silently replacing unassessed with 0)
            assessed_avg = weighted_score_sum / assessed_weight
            match_score = round(assessed_avg * (0.55 + 0.45 * (assessed_weight / total_weight)), 1)
            explanation = (
                f"Match score = {assessed_avg:.1f}% (weighted avg of assessed required skills) × "
                f"(0.55 + 0.45 × {coverage_pct:.0f}% coverage) = {match_score:.1f}%. "
                f"{len(unassessed_skills)} required skill(s) remain unassessed and are tracked separately "
                f"rather than silently treated as 0%."
            )
        else:
            assessed_avg = 0.0
            match_score = 0.0
            explanation = (
                "No required skills for this role have been assessed yet. "
                "Complete an assessment to calculate a verified match score."
            )

        computed.append({
            "role": role,
            "match_score": match_score,
            "coverage_percentage": coverage_pct,
            "assessed_avg": round(assessed_avg, 1),
            "strong_skills": strong_skills,
            "weak_skills": weak_skills,
            "unassessed_skills": unassessed_skills,
            "explanation": explanation,
        })

    # Rank roles by match score desc, then coverage desc
    computed.sort(key=lambda x: (x["match_score"], x["coverage_percentage"]), reverse=True)

    CareerRecommendation.query.filter_by(user_id=user_id).delete()
    LearningRecommendation.query.filter_by(user_id=user_id).delete()

    for rank, item in enumerate(computed, start=1):
        rec = CareerRecommendation(
            user_id=user_id,
            job_role_id=item["role"].id,
            rank_order=rank,
            match_score=item["match_score"],
            coverage_percentage=item["coverage_percentage"],
            strong_skills_json=item["strong_skills"],
            weak_skills_json=item["weak_skills"],
            unassessed_skills_json=item["unassessed_skills"],
            explanation_text=item["explanation"],
        )
        db.session.add(rec)

    # Generate rule-based learning plans focused on the top 3 recommended roles
    seen_learning_keys = set()
    for rank, item in enumerate(computed[:3], start=1):
        role = item["role"]
        # High priority: weak assessed skills
        for wk in sorted(item["weak_skills"], key=lambda x: x["score"]):
            key = (role.id, wk["skill"])
            if key in seen_learning_keys:
                continue
            seen_learning_keys.add(key)
            plan = get_learning_plan(wk["skill"], "weak", wk["score"], wk["target_score"])
            priority = "high" if wk["score"] < 50 else "medium"
            db.session.add(
                LearningRecommendation(
                    user_id=user_id,
                    job_role_id=role.id,
                    skill_id=wk["skill_id"],
                    skill_name=wk["skill"],
                    priority=priority,
                    gap_status="weak",
                    current_score=wk["score"],
                    target_score=wk["target_score"],
                    recommended_topics_json=plan["topics"],
                    action_steps=plan["action_steps"],
                )
            )
        # Medium/High priority: unassessed required skills
        for un in item["unassessed_skills"]:
            key = (role.id, un["skill"])
            if key in seen_learning_keys:
                continue
            seen_learning_keys.add(key)
            plan = get_learning_plan(un["skill"], "unassessed", None, un["target_score"])
            priority = "high" if rank == 1 else "medium"
            db.session.add(
                LearningRecommendation(
                    user_id=user_id,
                    job_role_id=role.id,
                    skill_id=un["skill_id"],
                    skill_name=un["skill"],
                    priority=priority,
                    gap_status="unassessed",
                    current_score=None,
                    target_score=un["target_score"],
                    recommended_topics_json=plan["topics"],
                    action_steps=plan["action_steps"],
                )
            )

    db.session.commit()
    return {
        "cluster": cluster_res,
        "recommendations_count": len(computed),
    }
