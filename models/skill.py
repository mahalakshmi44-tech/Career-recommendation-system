from database import db
from models.user import utcnow


class Skill(db.Model):
    __tablename__ = "skills"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    normalized_name = db.Column(db.String(100), unique=True, nullable=False, index=True)
    category = db.Column(db.String(60), default="Other", nullable=False, index=True)
    is_core_ml_feature = db.Column(db.Boolean, default=False, nullable=False)
    is_custom = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    questions = db.relationship("Question", backref="skill", lazy="dynamic", cascade="all, delete-orphan")


class CandidateSkill(db.Model):
    __tablename__ = "candidate_skills"
    __table_args__ = (db.UniqueConstraint("user_id", "skill_id", name="uq_user_skill"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    skill_id = db.Column(db.Integer, db.ForeignKey("skills.id", ondelete="CASCADE"), nullable=False)
    source = db.Column(db.String(30), default="manual", nullable=False)  # resume, manual
    is_confirmed = db.Column(db.Boolean, default=True, nullable=False)
    is_selected_for_assessment = db.Column(db.Boolean, default=True, nullable=False)
    proficiency_note = db.Column(db.String(40), nullable=True)
    latest_score = db.Column(db.Float, nullable=True)  # NULL = unassessed; 0.0 = actual zero
    last_assessed_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    skill = db.relationship("Skill", lazy="joined")
