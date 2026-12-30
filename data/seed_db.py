import csv
from pathlib import Path
from database import db
from models import JobRole, JobRoleSkill, Question, Skill
from data.skills_catalog import CORE_ML_FEATURES, SKILL_CATALOG, normalize_skill_key, resolve_skill_name
from data.seed_questions import SEED_QUESTIONS
from data.seed_extra_questions import EXTRA_SEED_QUESTIONS


def get_or_create_skill(name: str, category: str = "Other", is_core: bool = False, is_custom: bool = False) -> Skill:
    canonical = resolve_skill_name(name)
    norm = normalize_skill_key(canonical)
    skill = Skill.query.filter_by(normalized_name=norm).first()
    if skill:
        return skill
    skill = Skill(
        name=canonical,
        normalized_name=norm,
        category=category,
        is_core_ml_feature=is_core,
        is_custom=is_custom,
    )
    db.session.add(skill)
    db.session.flush()
    return skill


def seed_skills() -> dict:
    created = 0
    for item in SKILL_CATALOG:
        norm = normalize_skill_key(item["name"])
        existing = Skill.query.filter_by(normalized_name=norm).first()
        if not existing:
            db.session.add(
                Skill(
                    name=item["name"],
                    normalized_name=norm,
                    category=item["category"],
                    is_core_ml_feature=item.get("core", False),
                    is_custom=False,
                )
            )
            created += 1
        else:
            existing.is_core_ml_feature = item.get("core", False)
            existing.category = item["category"]
    db.session.commit()
    return {"skills_created": created, "total_skills": Skill.query.count()}


def seed_questions() -> dict:
    created = 0
    combined_bank = {**SEED_QUESTIONS, **EXTRA_SEED_QUESTIONS}
    for skill_name, q_list in combined_bank.items():
        skill = get_or_create_skill(skill_name, is_core=(skill_name in CORE_ML_FEATURES))
        existing_texts = {
            q.question_text for q in Question.query.filter_by(skill_id=skill.id).all()
        }
        for q_data in q_list:
            if q_data["question_text"] not in existing_texts:
                db.session.add(
                    Question(
                        skill_id=skill.id,
                        question_text=q_data["question_text"],
                        option_a=q_data["option_a"],
                        option_b=q_data["option_b"],
                        option_c=q_data["option_c"],
                        option_d=q_data["option_d"],
                        correct_answer=q_data["correct_answer"].upper(),
                        explanation=q_data.get("explanation", ""),
                        difficulty_level=q_data.get("difficulty_level", "fresher"),
                        source="seed",
                    )
                )
                created += 1
    db.session.commit()
    return {"questions_created": created, "total_questions": Question.query.count()}


def seed_job_roles(csv_path: str | None = None) -> dict:
    path = Path(csv_path) if csv_path else Path(__file__).resolve().parent / "job_roles.csv"
    created_roles = 0
    with path.open("r", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            title = row["title"].strip()
            role = JobRole.query.filter_by(title=title).first()
            if not role:
                role = JobRole(
                    title=title,
                    category=row["category"].strip(),
                    description=row["description"].strip(),
                    typical_focus=row.get("typical_focus", "").strip(),
                )
                db.session.add(role)
                db.session.flush()
                created_roles += 1
            else:
                role.category = row["category"].strip()
                role.description = row["description"].strip()
                role.typical_focus = row.get("typical_focus", "").strip()

            req_raw = row.get("required_skills", "").strip()
            if req_raw:
                for token in req_raw.split(";"):
                    parts = [p.strip() for p in token.split(":")]
                    if not parts or not parts[0]:
                        continue
                    skill_name = parts[0]
                    weight = float(parts[1]) if len(parts) > 1 and parts[1] else 1.0
                    min_score = float(parts[2]) if len(parts) > 2 and parts[2] else 65.0
                    skill = get_or_create_skill(skill_name)
                    existing_link = JobRoleSkill.query.filter_by(
                        job_role_id=role.id, skill_id=skill.id
                    ).first()
                    if not existing_link:
                        db.session.add(
                            JobRoleSkill(
                                job_role_id=role.id,
                                skill_id=skill.id,
                                importance_weight=weight,
                                minimum_target_score=min_score,
                                is_required=True,
                            )
                        )
    db.session.commit()
    return {"roles_created": created_roles, "total_roles": JobRole.query.count()}


def seed_all() -> dict:
    s = seed_skills()
    q = seed_questions()
    r = seed_job_roles()
    return {**s, **q, **r}
