# AI-Based Career Recommendation System

An end-to-end **candidate-only** web application built with **Python, Flask, MySQL (SQLAlchemy ORM), Scikit-learn (K-Means Clustering), PyMuPDF, Bootstrap 5, Chart.js, and Matplotlib**.

Candidates can register, upload PDF resumes, review extracted technical skills, manually add any additional technical skill, complete fresher-level skill assessments, inspect their numerical skill profile, explore K-Means skill clusters, and view transparent career role recommendations, skill gaps, and personalized learning paths.

> **Important ML Design Principle**
> - This system uses **Unsupervised Machine Learning (K-Means Clustering)** to discover groups of similar skill profiles.
> - It does **not** predict Placed / Not Placed and does **not** include any admin panel, admin login, or attendance tracking.
> - K-Means does **not** directly predict job titles; a separate transparent rule-based career mapping module compares assessed skill scores against developer-prepared job role requirements.
> - Synthetic sample records in `ml/reference_skill_dataset.csv` are explicitly labeled `synthetic_demo` and are **not** real candidate records.

---

## Key Features

1. **Candidate Authentication & Profile** (`/register`, `/login`, `/logout`, `/profile`)
   - Email validation, Werkzeug password hashing, duplicate account prevention, CSRF protection, session cookies, strict candidate-specific access control.
2. **PDF Resume Upload & Extraction** (`/resume/upload`, `/resume/analysis`)
   - PDF-only validation (extension, magic bytes `%PDF-`, size limit, corruption check, password check, empty check).
   - Scanned/image-only PDF detection with a clear OCR notice.
   - Extracts technical skills by category (with alias normalization and Java vs JavaScript disambiguation), projects, internships, and education using PyMuPDF.
3. **Skill Confirmation & Dynamic Skill Input** (`/skills/confirm`, `/skills/select`)
   - Confirm/remove extracted skills.
   - Searchable catalog and manual entry for **any** technical skill (e.g., `Java`, `React`, `AWS`, `Power BI`) with duplicate prevention and normalization (`reactjs` → `React`, `js` → `JavaScript`).
4. **Database-Backed Question Bank & Technical Assessment** (`/assessment`)
   - 80 verified fresher-level MCQs (10 each for `Java`, `Python`, `JavaScript`, `HTML`, `CSS`, `React`, `SQL`, `Node.js`).
   - Backend-only grading (`Score = Correct / Total × 100`). Correct answers are never exposed before submission.
   - Optional environment-configured LLM API (`LLM_API_KEY`) for generating validated questions on unknown custom skills; when unconfigured, the app clearly informs the candidate that questions are unavailable rather than displaying unrelated questions.
5. **Candidate Skill Profile & Missing-Value Transparency** (`/profile/skills`)
   - Consistent numerical feature vector (`0–100`).
   - Unassessed skills are stored as `NULL` (never silently overwritten with `0`), distinguished clearly from genuine `0%` scores.
6. **Unsupervised K-Means Clustering Pipeline** (`/clusters`)
   - Modular Python ML scripts: `ml/preprocessing.py`, `ml/cluster_evaluation.py`, `ml/clustering.py`, `ml/cluster_assignment.py`, `ml/visualization.py`.
   - Uses `StandardScaler`, Elbow Method (Inertia/WCSS), and Silhouette Score to select `K` dynamically (never forced to `K=3`).
   - Dynamically derives cluster labels & descriptions from fitted centroids (never hardcoded).
   - Saves fitted model, scaler, PCA visualizer, and metrics using Joblib.
   - Generates both interactive Chart.js plots (2D PCA scatter, centroid comparison) and Matplotlib diagnostics (Elbow/Silhouette, centroid heatmap).
7. **Career Role Mapping, Skill Gaps & Learning Paths** (`/recommendations`, `/skill-gaps`, `/learning`, `/dashboard`)
   - Transparent formula displaying weighted assessed average and requirement coverage percentage.
   - Explicitly separates **Strong Skills**, **Weak Assessed Skills**, and **Unassessed Skills**.
   - Rule-based learning improvement roadmap for the top 3 recommended roles.

---

## Project Structure

```text
├── app.py                     # Flask app factory & entry point
├── config.py                  # Environment-based configuration
├── database.py                # SQLAlchemy, Flask-Login, CSRFProtect instances
├── requirements.txt           # Python dependencies
├── .env.example               # Example environment configuration
├── sql/
│   └── schema.sql             # Complete MySQL 8.0 DDL (16 tables, no admin tables)
├── models/                    # SQLAlchemy ORM models (16 tables)
├── routes/                    # Flask Blueprints (auth, resume, skills, assessment, career)
├── services/                  # Resume parser/analyzer, skill, LLM, assessment, recommendation
├── data/
│   ├── skills_catalog.py      # Initial skill dictionary, aliases, core ML features
│   ├── job_roles.csv          # Developer-prepared job roles & skill requirements
│   ├── learning_catalog.py    # Rule-based learning plans
│   ├── seed_questions.py      # 80 fresher MCQs (10 per initial skill)
│   └── seed_db.py             # Idempotent database seeder
├── ml/
│   ├── generate_reference_data.py
│   ├── reference_skill_dataset.csv  # Labeled synthetic_demo reference dataset
│   ├── preprocessing.py
│   ├── cluster_evaluation.py
│   ├── clustering.py
│   ├── cluster_assignment.py
│   ├── visualization.py
│   └── artifacts/             # Saved Joblib model, scaler, PCA, metadata JSON
├── scripts/
│   ├── init_db.py             # Create tables & seed developer data
│   └── train_clusters.py      # Train/retrain K-Means on reference + real profiles
├── templates/                 # 15+ Bootstrap 5 + Jinja2 pages
├── static/                    # CSS, JS, and generated Matplotlib chart PNGs
├── uploads/                   # Secure randomized PDF storage
└── tests/                     # Automated Pytest suite
```

---

## Setup & Installation

### 1. Python Environment
```bash
python -m venv venv
# Windows PowerShell:
.\venv\Scripts\Activate.ps1
# Linux / macOS:
source venv/bin/activate

pip install -r requirements.txt
```

### 2. Configure Environment Variables (`.env`)
Copy `.env.example` to `.env` and update the values:
```bash
cp .env.example .env
```

For **MySQL** (primary database):
```env
SECRET_KEY=replace-with-strong-random-secret
DATABASE_URL=mysql+pymysql://root:your_mysql_password@localhost:3306/career_recommendation_db?charset=utf8mb4
```
Then create the database and tables using the SQL initialization script:
```bash
mysql -u root -p < sql/schema.sql
```
*(Note: For quick local testing without MySQL installed, you may temporarily set `DATABASE_URL=sqlite:///career_recommendation.db` in `.env`.)*

### 3. Seed Developer Data (Skills, Questions, Job Roles)
```bash
python scripts/init_db.py
```

### 4. Prepare Dataset & Train K-Means Clustering Model
```bash
python -m ml.generate_reference_data
python scripts/train_clusters.py
```
This preprocesses `ml/reference_skill_dataset.csv` plus any anonymized real candidate profiles with ≥2 assessed core skills, evaluates `K` via Elbow & Silhouette Score, saves the Joblib artifacts to `ml/artifacts/`, records the version in `cluster_training_history`, and generates Matplotlib charts in `static/images/charts/`.

### 5. Run the Application
```bash
python app.py
```
Open **http://127.0.0.1:5000** in your browser.

---

## Running Automated Tests

```bash
pytest -v
```
Tests run against an isolated in-memory SQLite database and temporary ML artifact directory, covering registration, login, duplicate prevention, PDF validation, OCR detection, skill extraction (including Java vs JavaScript disambiguation), alias normalization, backend scoring (including actual `0%` vs `NULL` unassessed), missing-value handling, `StandardScaler` preprocessing, Elbow/Silhouette K-Means evaluation, small dataset error handling, cluster assignment, career role mapping, skill gap analysis, and cross-candidate access isolation.

---

## Deployment Checklist

1. Set a strong random `SECRET_KEY` and `SESSION_COOKIE_SECURE=true` behind HTTPS.
2. Point `DATABASE_URL` to a managed MySQL 8.0+ instance and run `sql/schema.sql` + `python scripts/init_db.py`.
3. Run `python scripts/train_clusters.py` on initial deploy and schedule periodic retraining as real candidate profiles accumulate.
4. Serve the Flask app with a production WSGI server (e.g., `gunicorn "app:create_app()"` on Linux or `waitress-serve` on Windows).
5. Ensure the `uploads/` folder is non-public and backed up or replaced with private object storage.

---

## External Credentials & Datasets You Must Provide

- **MySQL credentials (`DATABASE_URL`)**: Required to connect to your local or production MySQL server. (Optional SQLite fallback works immediately for local demo/tests.)
- **Optional LLM API key (`LLM_API_KEY`, `LLM_API_URL`, `LLM_MODEL`)**: Only needed if you want automatic MCQ generation for custom skills outside the built-in 8-skill bank. Without it, the application still works completely and clearly flags unavailable question sets.
- **Real historical candidate dataset (optional)**: The bundled `ml/reference_skill_dataset.csv` contains 160 clearly labeled `synthetic_demo` profiles for initialization and demonstration. As real candidates complete assessments on your deployed app, `python scripts/train_clusters.py` automatically includes their anonymized numerical skill profiles (with zero personal identifiers).
