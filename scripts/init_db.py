"""Initialize database tables and seed developer-prepared skills, questions, and job roles."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import create_app  # noqa: E402
from database import db  # noqa: E402
from data.seed_db import seed_all  # noqa: E402


def main():
    app = create_app()
    with app.app_context():
        db.create_all()
        stats = seed_all()
        print("Database initialization complete:")
        for k, v in stats.items():
            print(f"  - {k}: {v}")


if __name__ == "__main__":
    main()
