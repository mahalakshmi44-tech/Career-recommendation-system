from models import (
    Assessment,
    AssessmentQuestion,
    CandidateSkill,
    CareerRecommendation,
    JobRole,
    Question,
    Resume,
    Skill,
    User,
)
from tests.conftest import make_text_pdf_bytes, register_and_login


def test_registration_login_and_duplicate_prevention(client):
    r1 = register_and_login(client, "carol@example.com", "Secret123", "Carol Dev")
    assert r1.status_code == 200
    assert b"Welcome, Carol Dev" in r1.data

    client.post("/logout", follow_redirects=True)

    # Duplicate email prevented
    r_dup = client.post(
        "/register",
        data={
            "full_name": "Carol Two",
            "email": "carol@example.com",
            "password": "Secret123",
            "confirm_password": "Secret123",
            "qualification": "B.Sc",
            "department": "IT",
            "graduation_year": "2026",
        },
    )
    assert r_dup.status_code == 400
    assert b"already exists" in r_dup.data

    # Invalid login rejected
    bad_login = client.post("/login", data={"email": "carol@example.com", "password": "wrong"})
    assert bad_login.status_code == 401

    # Valid login works
    good_login = client.post(
        "/login",
        data={"email": "carol@example.com", "password": "Secret123"},
        follow_redirects=True,
    )
    assert good_login.status_code == 200
    assert b"Welcome, Carol Dev" in good_login.data


def test_seed_question_bank_and_no_unrequested_admin(app, client):
    with app.app_context():
        for sk_name in ["Java", "Python", "JavaScript", "HTML", "CSS", "React", "SQL", "Node.js"]:
            sk = Skill.query.filter_by(name=sk_name).first()
            assert sk is not None
            count = Question.query.filter_by(skill_id=sk.id).count()
            assert count >= 10, f"Expected >=10 questions for {sk_name}, got {count}"
        assert JobRole.query.count() >= 6

    # Ensure no admin routes exist
    assert client.get("/admin").status_code == 404
    assert client.get("/admin/login").status_code == 404


def test_end_to_end_assessment_scoring_clustering_recommendations_and_isolation(app, client):
    register_and_login(client, "dave@example.com", "Pass1234", "Dave Coder")

    # Add 3 core skills: Java, SQL, and unknown skill AWS
    client.post("/api/skills/add", json={"skill_name": "Java"})
    client.post("/api/skills/add", json={"skill_name": "SQL"})
    client.post("/api/skills/add", json={"skill_name": "AWS"})

    with app.app_context():
        java_skill = Skill.query.filter_by(name="Java").first()
        sql_skill = Skill.query.filter_by(name="SQL").first()
        aws_skill = Skill.query.filter_by(name="AWS").first()

    # Starting assessment with ONLY AWS refuses cleanly (never serves unrelated questions)
    no_q = client.post("/assessment/start", data={"skill_ids": [str(aws_skill.id)]}, follow_redirects=True)
    assert b"No questions are available" in no_q.data

    # Start assessment for Java & SQL
    start_resp = client.post(
        "/assessment/start",
        data={"skill_ids": [str(java_skill.id), str(sql_skill.id)]},
        follow_redirects=False,
    )
    assert start_resp.status_code == 302
    assessment_url = start_resp.headers["Location"]
    assessment_id = int(assessment_url.rstrip("/").split("/")[-1])

    # Load assessment page and verify correct answers are NOT leaked
    take_page = client.get(assessment_url)
    assert take_page.status_code == 200
    assert b"correct_answer" not in take_page.data

    # Submit answers: get ALL Java right (100%) and ALL SQL wrong (0% — actual zero!)
    form_data = {}
    with app.app_context():
        aqs = AssessmentQuestion.query.filter_by(assessment_id=assessment_id).all()
        for aq in aqs:
            q = aq.question
            if aq.skill_id == java_skill.id:
                form_data[f"q_{q.id}"] = q.correct_answer
            else:
                wrong = "A" if q.correct_answer != "A" else "B"
                form_data[f"q_{q.id}"] = wrong

    submit_resp = client.post(assessment_url, data=form_data, follow_redirects=True)
    assert submit_resp.status_code == 200
    assert b"50.0%" in submit_resp.data  # 10/20 overall

    # Verify DB scores distinguish Java=100, SQL=0 (actual zero), Python=NULL (unassessed)
    with app.app_context():
        dave = User.query.filter_by(email="dave@example.com").first()
        cs_java = CandidateSkill.query.filter_by(user_id=dave.id, skill_id=java_skill.id).first()
        cs_sql = CandidateSkill.query.filter_by(user_id=dave.id, skill_id=sql_skill.id).first()
        assert cs_java.latest_score == 100.0
        assert cs_sql.latest_score == 0.0

        recs = CareerRecommendation.query.filter_by(user_id=dave.id).order_by(CareerRecommendation.rank_order.asc()).all()
        assert len(recs) >= 5
        # Java Backend Developer should rank high because Java=100%
        java_role = next(r for r in recs if r.job_role.title == "Java Backend Developer")
        assert any(s["skill"] == "Java" for s in java_role.strong_skills_json)
        assert any(s["skill"] == "SQL" for s in java_role.weak_skills_json)
        assert any(s["skill"] == "Spring Boot" for s in java_role.unassessed_skills_json)

    # All candidate pages load cleanly with 200 OK
    for path in [
        "/dashboard",
        "/profile",
        "/resume/upload",
        "/resume/analysis",
        "/skills/confirm",
        "/skills/select",
        "/assessment",
        f"/assessment/{assessment_id}/result",
        "/profile/skills",
        "/clusters",
        "/recommendations",
        "/skill-gaps",
        "/learning",
        "/api/charts/dashboard",
        "/api/charts/clusters",
    ]:
        page = client.get(path)
        assert page.status_code == 200, f"Expected 200 for {path}, got {page.status_code}"

    # Logout and register a SECOND candidate to test strict access isolation
    client.post("/logout", follow_redirects=True)
    register_and_login(client, "eve@example.com", "Pass1234", "Eve Other")

    # Eve cannot access Dave's assessment result or take page
    assert client.get(f"/assessment/{assessment_id}/result").status_code == 404
    assert client.get(f"/assessment/{assessment_id}").status_code == 404

    # Even with zero pre-added skills, Eve sees quick-start core skills on /assessment and can start directly
    assess_page = client.get("/assessment")
    assert assess_page.status_code == 200
    assert b"Start Combined Assessment" in assess_page.data
    assert b"Python" in assess_page.data
    with app.app_context():
        py_skill = Skill.query.filter_by(name="Python").first()
        js_skill = Skill.query.filter_by(name="JavaScript").first()
    quick_start = client.post(
        "/assessment/start",
        data={"skill_ids": [str(py_skill.id), str(js_skill.id)]},
        follow_redirects=False,
    )
    assert quick_start.status_code == 302
    assert "/assessment/" in quick_start.headers["Location"]
