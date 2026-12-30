from database import db
from models.user import utcnow


class Resume(db.Model):
    __tablename__ = "resumes"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    original_filename = db.Column(db.String(255), nullable=False)
    stored_filename = db.Column(db.String(255), unique=True, nullable=False)
    file_size_bytes = db.Column(db.Integer, nullable=False)
    page_count = db.Column(db.Integer, default=0, nullable=False)
    extracted_text = db.Column(db.Text, nullable=True)
    analysis_json = db.Column(db.JSON, nullable=True)
    extraction_status = db.Column(db.String(40), default="processed", nullable=False)
    status_message = db.Column(db.String(255), nullable=True)
    uploaded_at = db.Column(db.DateTime, default=utcnow, nullable=False)
