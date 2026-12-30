"""Candidate skill management: normalization, manual entry, confirmation, and duplicate prevention."""

from __future__ import annotations

import re
from database import db
from models import CandidateSkill, Question, Skill
from data.skills_catalog import CATALOG_BY_NAME, CORE_ML_FEATURES, normalize_skill_key, resolve_skill_name

ALLOWED_SKILL_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9\s\+\#\.\-_/]{0,60}$")


def validate_skill_name(raw_name: str) -> str:
    cleaned = re.sub(r"\s+", " ", (raw_name or "").strip())
    if not cleaned:
        raise ValueError("Please enter a skill name.")
    if len(cleaned) > 60:
        raise ValueError("Skill name must be 60 characters or fewer.")
    if not ALLOWED_SKILL_PATTERN.match(cleaned):
        raise ValueError("Skill name contains unsupported characters.")
    return cleaned


def get_or_create_skill_record(raw_name: str, default_category: str = "Custom / Other") -> tuple[Skill, bool]:
    """Normalize and look up a skill; create a custom Skill row if not yet in the DB."""
    validated = validate_skill_name(raw_name)
    canonical = resolve_skill_name(validated)
    norm = normalize_skill_key(canonical)

    existing = Skill.query.filter_by(normalized_name=norm).first()
    if existing:
        return existing, False

    catalog_info = CATALOG_BY_NAME.get(canonical)
    skill = Skill(
        name=canonical,
        normalized_name=norm,
        category=catalog_info["category"] if catalog_info else default_category,
        is_core_ml_feature=canonical in CORE_ML_FEATURES,
        is_custom=catalog_info is None,
    )
    db.session.add(skill)
    db.session.flush()
    return skill, True


def add_skill_to_candidate(
    user_id: int,
    raw_name: str,
    source: str = "manual",
    is_confirmed: bool = True,
    is_selected: bool = True,
) -> tuple[CandidateSkill, bool, Skill]:
    """Add a skill to a candidate profile with duplicate prevention.

    Returns (candidate_skill, was_created, skill).
    """
    skill, _ = get_or_create_skill_record(raw_name)
    existing = CandidateSkill.query.filter_by(user_id=user_id, skill_id=skill.id).first()
    if existing:
        if source == "manual" and not existing.is_confirmed:
            existing.is_confirmed = True
            existing.is_selected_for_assessment = True
            db.session.commit()
        return existing, False, skill

    cs = CandidateSkill(
        user_id=user_id,
        skill_id=skill.id,
        source=source,
        is_confirmed=is_confirmed,
        is_selected_for_assessment=is_selected,
        latest_score=None,  # Explicitly unassessed, NOT 0
    )
    db.session.add(cs)
    db.session.commit()
    return cs, True, skill


def search_skills(query: str, limit: int = 12) -> list[dict]:
    term = normalize_skill_key(query)
    q = Skill.query
    if term:
        q = q.filter(Skill.normalized_name.contains(term))
    rows = q.order_by(Skill.is_core_ml_feature.desc(), Skill.name.asc()).limit(limit).all()
    results = []
    for sk in rows:
        q_count = Question.query.filter_by(skill_id=sk.id).count()
        results.append({
            "id": sk.id,
            "name": sk.name,
            "category": sk.category,
            "is_core_ml_feature": sk.is_core_ml_feature,
            "question_count": q_count,
        })
    return results
