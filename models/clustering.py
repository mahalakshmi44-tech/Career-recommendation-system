from database import db
from models.user import utcnow


class ClusterTrainingHistory(db.Model):
    __tablename__ = "cluster_training_history"

    id = db.Column(db.Integer, primary_key=True)
    model_version = db.Column(db.String(40), unique=True, nullable=False)
    n_clusters = db.Column(db.Integer, nullable=False)
    n_total_records = db.Column(db.Integer, nullable=False)
    n_reference_records = db.Column(db.Integer, default=0, nullable=False)
    n_real_records = db.Column(db.Integer, default=0, nullable=False)
    silhouette_score = db.Column(db.Float, nullable=True)
    inertia = db.Column(db.Float, nullable=True)
    imputation_strategy = db.Column(db.String(60), default="column_median", nullable=False)
    feature_columns_json = db.Column(db.JSON, nullable=False)
    evaluation_metrics_json = db.Column(db.JSON, nullable=False)
    cluster_summaries_json = db.Column(db.JSON, nullable=False)
    trained_at = db.Column(db.DateTime, default=utcnow, nullable=False)


class CandidateCluster(db.Model):
    __tablename__ = "candidate_clusters"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    training_history_id = db.Column(
        db.Integer, db.ForeignKey("cluster_training_history.id", ondelete="SET NULL"), nullable=True
    )
    model_version = db.Column(db.String(40), nullable=False)
    cluster_id = db.Column(db.Integer, nullable=False)
    cluster_label = db.Column(db.String(120), nullable=False)
    cluster_description = db.Column(db.Text, nullable=False)
    distance_to_centroid = db.Column(db.Float, nullable=True)
    strongest_skills_json = db.Column(db.JSON, nullable=True)
    weakest_skills_json = db.Column(db.JSON, nullable=True)
    assessed_features_count = db.Column(db.Integer, default=0, nullable=False)
    imputed_features_json = db.Column(db.JSON, nullable=True)
    assigned_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    training_history = db.relationship("ClusterTrainingHistory", lazy="joined")
