from database import db
from models.user import utcnow


class Question(db.Model):
    __tablename__ = "questions"

    id = db.Column(db.Integer, primary_key=True)
    skill_id = db.Column(db.Integer, db.ForeignKey("skills.id", ondelete="CASCADE"), nullable=False, index=True)
    question_text = db.Column(db.Text, nullable=False)
    option_a = db.Column(db.String(350), nullable=False)
    option_b = db.Column(db.String(350), nullable=False)
    option_c = db.Column(db.String(350), nullable=False)
    option_d = db.Column(db.String(350), nullable=False)
    correct_answer = db.Column(db.String(1), nullable=False)  # A, B, C, or D
    explanation = db.Column(db.Text, nullable=True)
    difficulty_level = db.Column(db.String(20), default="fresher", nullable=False)
    source = db.Column(db.String(30), default="seed", nullable=False)  # seed, llm_generated
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)


class Assessment(db.Model):
    __tablename__ = "assessments"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    status = db.Column(db.String(25), default="in_progress", nullable=False)
    total_questions = db.Column(db.Integer, default=0, nullable=False)
    total_correct = db.Column(db.Integer, default=0, nullable=False)
    overall_score = db.Column(db.Float, nullable=True)
    started_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    completed_at = db.Column(db.DateTime, nullable=True)

    assessment_questions = db.relationship(
        "AssessmentQuestion", backref="assessment", lazy="dynamic", cascade="all, delete-orphan"
    )
    answers = db.relationship(
        "CandidateAnswer", backref="assessment", lazy="dynamic", cascade="all, delete-orphan"
    )
    scores = db.relationship(
        "AssessmentScore", backref="assessment", lazy="dynamic", cascade="all, delete-orphan"
    )


class AssessmentQuestion(db.Model):
    __tablename__ = "assessment_questions"
    __table_args__ = (db.UniqueConstraint("assessment_id", "question_id", name="uq_assessment_question"),)

    id = db.Column(db.Integer, primary_key=True)
    assessment_id = db.Column(db.Integer, db.ForeignKey("assessments.id", ondelete="CASCADE"), nullable=False, index=True)
    question_id = db.Column(db.Integer, db.ForeignKey("questions.id", ondelete="CASCADE"), nullable=False)
    skill_id = db.Column(db.Integer, db.ForeignKey("skills.id", ondelete="CASCADE"), nullable=False)
    display_order = db.Column(db.Integer, default=1, nullable=False)

    question = db.relationship("Question", lazy="joined")
    skill = db.relationship("Skill", lazy="joined")


class CandidateAnswer(db.Model):
    __tablename__ = "candidate_answers"
    __table_args__ = (db.UniqueConstraint("assessment_id", "question_id", name="uq_answer_aq"),)

    id = db.Column(db.Integer, primary_key=True)
    assessment_id = db.Column(db.Integer, db.ForeignKey("assessments.id", ondelete="CASCADE"), nullable=False)
    question_id = db.Column(db.Integer, db.ForeignKey("questions.id", ondelete="CASCADE"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    selected_option = db.Column(db.String(1), nullable=True)
    is_correct = db.Column(db.Boolean, default=False, nullable=False)
    answered_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    question = db.relationship("Question", lazy="joined")


class AssessmentScore(db.Model):
    __tablename__ = "assessment_scores"
    __table_args__ = (db.UniqueConstraint("assessment_id", "skill_id", name="uq_score_assessment_skill"),)

    id = db.Column(db.Integer, primary_key=True)
    assessment_id = db.Column(db.Integer, db.ForeignKey("assessments.id", ondelete="CASCADE"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    skill_id = db.Column(db.Integer, db.ForeignKey("skills.id", ondelete="CASCADE"), nullable=False)
    total_questions = db.Column(db.Integer, nullable=False)
    correct_answers = db.Column(db.Integer, nullable=False)
    incorrect_answers = db.Column(db.Integer, nullable=False)
    score_percentage = db.Column(db.Float, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    skill = db.relationship("Skill", lazy="joined")
