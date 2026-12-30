from database import db
from models.user import utcnow


class JobRole(db.Model):
    __tablename__ = "job_roles"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(120), unique=True, nullable=False)
    category = db.Column(db.String(80), nullable=False)
    description = db.Column(db.Text, nullable=False)
    typical_focus = db.Column(db.String(200), nullable=True)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    required_skills = db.relationship(
        "JobRoleSkill", backref="job_role", lazy="joined", cascade="all, delete-orphan"
    )


class JobRoleSkill(db.Model):
    __tablename__ = "job_role_skills"
    __table_args__ = (db.UniqueConstraint("job_role_id", "skill_id", name="uq_role_skill"),)

    id = db.Column(db.Integer, primary_key=True)
    job_role_id = db.Column(db.Integer, db.ForeignKey("job_roles.id", ondelete="CASCADE"), nullable=False)
    skill_id = db.Column(db.Integer, db.ForeignKey("skills.id", ondelete="CASCADE"), nullable=False)
    importance_weight = db.Column(db.Float, default=1.0, nullable=False)
    minimum_target_score = db.Column(db.Float, default=65.0, nullable=False)
    is_required = db.Column(db.Boolean, default=True, nullable=False)

    skill = db.relationship("Skill", lazy="joined")


class CareerRecommendation(db.Model):
    __tablename__ = "career_recommendations"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    job_role_id = db.Column(db.Integer, db.ForeignKey("job_roles.id", ondelete="CASCADE"), nullable=False)
    rank_order = db.Column(db.Integer, default=1, nullable=False)
    match_score = db.Column(db.Float, nullable=False)
    coverage_percentage = db.Column(db.Float, nullable=False)
    strong_skills_json = db.Column(db.JSON, nullable=True)
    weak_skills_json = db.Column(db.JSON, nullable=True)
    unassessed_skills_json = db.Column(db.JSON, nullable=True)
    explanation_text = db.Column(db.Text, nullable=False)
    generated_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    job_role = db.relationship("JobRole", lazy="joined")


class LearningRecommendation(db.Model):
    __tablename__ = "learning_recommendations"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    job_role_id = db.Column(db.Integer, db.ForeignKey("job_roles.id", ondelete="SET NULL"), nullable=True)
    skill_id = db.Column(db.Integer, db.ForeignKey("skills.id", ondelete="SET NULL"), nullable=True)
    skill_name = db.Column(db.String(100), nullable=False)
    priority = db.Column(db.String(20), default="medium", nullable=False)
    gap_status = db.Column(db.String(25), nullable=False)  # weak, unassessed
    current_score = db.Column(db.Float, nullable=True)
    target_score = db.Column(db.Float, default=70.0, nullable=False)
    recommended_topics_json = db.Column(db.JSON, nullable=True)
    action_steps = db.Column(db.Text, nullable=False)
    generated_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    job_role = db.relationship("JobRole", lazy="joined")
