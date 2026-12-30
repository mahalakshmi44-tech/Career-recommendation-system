from flask import Blueprint, current_app, jsonify, render_template
from flask_login import current_user, login_required
from database import db

from models import (
    Assessment,
    CandidateCluster,
    CandidateSkill,
    CareerRecommendation,
    ClusterTrainingHistory,
    LearningRecommendation,
    Resume,
    Skill,
)
from data.skills_catalog import CORE_ML_FEATURES
from ml.clustering import load_artifacts
from services.assessment_service import get_candidate_core_skill_vector
from services.recommendation_service import refresh_candidate_insights

career_bp = Blueprint("career", __name__)


def _ensure_insights(user_id: int):
    """Ensure recommendations are fresh when the user has assessed skills."""
    assessed_any = CandidateSkill.query.filter(
        CandidateSkill.user_id == user_id,
        CandidateSkill.latest_score.isnot(None),
    ).first()
    existing_recs = CareerRecommendation.query.filter_by(user_id=user_id).first()
    if assessed_any or not existing_recs:
        refresh_candidate_insights(user_id)


@career_bp.route("/dashboard")
@login_required
def dashboard():
    latest_resume = (
        Resume.query.filter_by(user_id=current_user.id)
        .order_by(Resume.uploaded_at.desc())
        .first()
    )
    confirmed_skills = (
        CandidateSkill.query.filter_by(user_id=current_user.id, is_confirmed=True)
        .join(Skill, CandidateSkill.skill_id == Skill.id)
        .order_by(CandidateSkill.latest_score.desc().nullslast(), Skill.name.asc())
        .all()
    )
    extracted_count = CandidateSkill.query.filter_by(
        user_id=current_user.id, source="resume"
    ).count()
    assessed_skills = [cs for cs in confirmed_skills if cs.latest_score is not None]
    unassessed_skills = [cs for cs in confirmed_skills if cs.latest_score is None]
    completed_assessments = Assessment.query.filter_by(
        user_id=current_user.id, status="completed"
    ).count()

    if assessed_skills:
        _ensure_insights(current_user.id)

    cluster = (
        CandidateCluster.query.filter_by(user_id=current_user.id)
        .order_by(CandidateCluster.assigned_at.desc())
        .first()
    )
    recommendations = (
        CareerRecommendation.query.filter_by(user_id=current_user.id)
        .order_by(CareerRecommendation.rank_order.asc())
        .limit(5)
        .all()
    )
    learning_items = (
        LearningRecommendation.query.filter_by(user_id=current_user.id)
        .order_by(LearningRecommendation.priority.asc(), LearningRecommendation.id.asc())
        .limit(6)
        .all()
    )

    strong_skills = [cs for cs in assessed_skills if cs.latest_score >= 70.0]
    weak_skills = [cs for cs in assessed_skills if cs.latest_score < 70.0]
    avg_score = (
        round(sum(cs.latest_score for cs in assessed_skills) / len(assessed_skills), 1)
        if assessed_skills
        else None
    )

    return render_template(
        "dashboard.html",
        latest_resume=latest_resume,
        extracted_count=extracted_count,
        confirmed_skills=confirmed_skills,
        assessed_skills=assessed_skills,
        unassessed_skills=unassessed_skills,
        strong_skills=strong_skills,
        weak_skills=weak_skills,
        completed_assessments=completed_assessments,
        avg_score=avg_score,
        cluster=cluster,
        recommendations=recommendations,
        learning_items=learning_items,
    )


@career_bp.route("/profile/skills")
@login_required
def skill_profile():
    core_vec = get_candidate_core_skill_vector(current_user.id)
    all_confirmed = (
        CandidateSkill.query.filter_by(user_id=current_user.id, is_confirmed=True)
        .join(Skill, CandidateSkill.skill_id == Skill.id)
        .order_by(Skill.is_core_ml_feature.desc(), Skill.category.asc(), Skill.name.asc())
        .all()
    )
    artifacts = load_artifacts(current_app.config.get("ML_ARTIFACTS_DIR"))
    imputation_strategy = (
        artifacts["metadata"].get("imputation_strategy", "column_median")
        if artifacts
        else "column_median"
    )
    imputation_values = (
        artifacts["metadata"].get("imputation_values", {})
        if artifacts
        else {}
    )
    return render_template(
        "skill_profile.html",
        core_features=CORE_ML_FEATURES,
        core_vec=core_vec,
        all_confirmed=all_confirmed,
        imputation_strategy=imputation_strategy,
        imputation_values=imputation_values,
    )


@career_bp.route("/clusters")
@login_required
def clusters():
    artifacts = load_artifacts(current_app.config.get("ML_ARTIFACTS_DIR"))
    metadata = artifacts["metadata"] if artifacts else None

    history = (
        ClusterTrainingHistory.query.order_by(ClusterTrainingHistory.trained_at.desc()).first()
    )
    refresh_candidate_insights(current_user.id)
    candidate_cluster = (
        CandidateCluster.query.filter_by(user_id=current_user.id)
        .order_by(CandidateCluster.assigned_at.desc())
        .first()
    )

    core_vec = get_candidate_core_skill_vector(current_user.id)
    assessed_core_count = sum(1 for v in core_vec.values() if v is not None)
    min_req = current_app.config.get("MIN_CANDIDATE_ASSESSED_SKILLS", 2)

    return render_template(
        "clusters.html",
        metadata=metadata,
        history=history,
        candidate_cluster=candidate_cluster,
        assessed_core_count=assessed_core_count,
        min_req=min_req,
    )


@career_bp.route("/recommendations")
@login_required
def recommendations():
    refresh_candidate_insights(current_user.id)
    recs = (
        CareerRecommendation.query.filter_by(user_id=current_user.id)
        .order_by(CareerRecommendation.rank_order.asc())
        .all()
    )
    cluster = (
        CandidateCluster.query.filter_by(user_id=current_user.id)
        .order_by(CandidateCluster.assigned_at.desc())
        .first()
    )
    return render_template("recommendations.html", recommendations=recs, cluster=cluster)


@career_bp.route("/skill-gaps")
@login_required
def skill_gaps():
    refresh_candidate_insights(current_user.id)
    recs = (
        CareerRecommendation.query.filter_by(user_id=current_user.id)
        .order_by(CareerRecommendation.rank_order.asc())
        .all()
    )
    return render_template("skill_gaps.html", recommendations=recs)


@career_bp.route("/learning")
@login_required
def learning():
    refresh_candidate_insights(current_user.id)
    items = (
        LearningRecommendation.query.filter_by(user_id=current_user.id)
        .order_by(
            db.case((LearningRecommendation.priority == "high", 1), (LearningRecommendation.priority == "medium", 2), else_=3),
            LearningRecommendation.gap_status.asc(),
        )
        .all()
    )
    # Group by job role title for clear roadmap display
    grouped = {}
    for item in items:
        role_title = item.job_role.title if item.job_role else "General Improvement"
        grouped.setdefault(role_title, []).append(item)
    return render_template("learning.html", grouped_plans=grouped, total_items=len(items))


@career_bp.route("/api/charts/dashboard")
@login_required
def api_dashboard_charts():
    confirmed = (
        CandidateSkill.query.filter_by(user_id=current_user.id, is_confirmed=True)
        .join(Skill, CandidateSkill.skill_id == Skill.id)
        .order_by(Skill.name.asc())
        .all()
    )
    assessed = [cs for cs in confirmed if cs.latest_score is not None]
    core_vec = get_candidate_core_skill_vector(current_user.id)

    recs = (
        CareerRecommendation.query.filter_by(user_id=current_user.id)
        .order_by(CareerRecommendation.rank_order.asc())
        .limit(6)
        .all()
    )

    artifacts = load_artifacts(current_app.config.get("ML_ARTIFACTS_DIR"))
    cluster_dist = []
    if artifacts:
        for s in artifacts["metadata"]["cluster_summaries"]:
            cluster_dist.append({
                "label": f"C{s['cluster_id']}: {s['label'].replace(' Profile', '')}",
                "count": s["member_count"],
            })

    return jsonify({
        "skill_bar": {
            "labels": [cs.skill.name for cs in assessed],
            "scores": [round(cs.latest_score, 1) for cs in assessed],
        },
        "skill_radar": {
            "labels": list(core_vec.keys()),
            # Radar shows null gaps transparently (Chart.js spanGaps=false shows missing honestly)
            "scores": [round(v, 1) if v is not None else None for v in core_vec.values()],
        },
        "role_match": {
            "labels": [r.job_role.title for r in recs],
            "scores": [round(r.match_score, 1) for r in recs],
            "coverage": [round(r.coverage_percentage, 1) for r in recs],
        },
        "cluster_distribution": cluster_dist,
    })


@career_bp.route("/api/charts/clusters")
@login_required
def api_cluster_charts():
    artifacts = load_artifacts(current_app.config.get("ML_ARTIFACTS_DIR"))
    if not artifacts:
        return jsonify({"available": False})

    meta = artifacts["metadata"]
    from ml.cluster_assignment import assign_candidate_cluster

    core_vec = get_candidate_core_skill_vector(current_user.id)
    cand_assign = assign_candidate_cluster(
        skill_scores=core_vec,
        artifacts_dir=current_app.config.get("ML_ARTIFACTS_DIR"),
        min_assessed_skills=current_app.config.get("MIN_CANDIDATE_ASSESSED_SKILLS", 2),
    )

    return jsonify({
        "available": True,
        "feature_columns": meta["feature_columns"],
        "cluster_summaries": meta["cluster_summaries"],
        "evaluation": meta["evaluation"],
        "pca_explained_variance_pct": meta.get("pca_explained_variance_pct", []),
        "pca_points": meta.get("pca_points", []),
        "pca_centroids": meta.get("pca_centroids", []),
        "candidate_point": cand_assign.get("pca_coord") if cand_assign.get("assigned") else None,
        "candidate_cluster_id": cand_assign.get("cluster_id") if cand_assign.get("assigned") else None,
    })


