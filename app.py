import os
from pathlib import Path
from flask import Flask, render_template
from flask_wtf.csrf import CSRFError

from config import Config
from database import csrf, db, login_manager
from models import User


def create_app(config_class=Config) -> Flask:
    app = Flask(__name__)
    app.config.from_object(config_class)

    for folder in (
        app.config["UPLOAD_FOLDER"],
        app.config["ML_ARTIFACTS_DIR"],
        app.config["STATIC_CHARTS_DIR"],
    ):
        try:
            Path(folder).mkdir(parents=True, exist_ok=True)
        except OSError:
            pass

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)

    # On serverless environments (Vercel), initialize tables & seed catalog on cold start
    if os.environ.get("VERCEL") == "1" and not app.config.get("TESTING"):
        with app.app_context():
            try:
                db.create_all()
                from models import Skill, Question, JobRole

                if Skill.query.count() == 0 or Question.query.count() == 0 or JobRole.query.count() == 0:
                    from data.seed_db import seed_all

                    seed_all()
            except Exception as exc:
                app.logger.warning("Database initialization skipped during startup: %s", exc)

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id))

    # Register blueprints (candidate-only system; no admin blueprint)
    from routes.auth import auth_bp
    from routes.resume import resume_bp
    from routes.skills import skills_bp
    from routes.assessment import assessment_bp
    from routes.career import career_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(resume_bp)
    app.register_blueprint(skills_bp)
    app.register_blueprint(assessment_bp)
    app.register_blueprint(career_bp)

    @app.errorhandler(404)
    def not_found(e):
        return render_template("error.html", code=404, message="The requested page or resource could not be found."), 404

    @app.errorhandler(403)
    def forbidden(e):
        return render_template("error.html", code=403, message="You do not have permission to access this resource."), 403

    @app.errorhandler(413)
    def too_large(e):
        max_mb = app.config["MAX_CONTENT_LENGTH"] / (1024 * 1024)
        return render_template("error.html", code=413, message=f"Uploaded file exceeds the {max_mb:.1f} MB limit."), 413

    @app.errorhandler(CSRFError)
    def handle_csrf_error(e):
        return render_template("error.html", code=400, message=f"Security token error: {e.description}. Please refresh and try again."), 400

    return app


app = create_app()


if __name__ == "__main__":
    with app.app_context():
        db.create_all()
        # Automatically seed developer catalog if database is brand new
        from models import Skill, Question, JobRole

        if Skill.query.count() == 0 or Question.query.count() == 0 or JobRole.query.count() == 0:
            from data.seed_db import seed_all

            summary = seed_all()
            print(f"[Init] Seeded database: {summary}")

        # Ensure initial reference clustering model exists
        from ml.clustering import load_artifacts

        if load_artifacts(app.config["ML_ARTIFACTS_DIR"]) is None:
            from scripts.train_clusters import run_training_pipeline

            run_training_pipeline(app)

    debug = os.environ.get("FLASK_DEBUG", "false").lower() == "true"
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", "5000")), debug=debug)
