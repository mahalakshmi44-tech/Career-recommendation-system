import io
import pytest

from services.resume_analyzer import analyze_resume_text, extract_skills_from_text
from services.resume_parser import ResumeValidationError, validate_and_extract_pdf
from tests.conftest import make_image_only_pdf_bytes, make_text_pdf_bytes, register_and_login


SAMPLE_RESUME_TEXT = """
Priya Sharma
Software Engineering Graduate

Education
B.Tech in Computer Science, 2026

Technical Skills
Programming: Python, JavaScript, C++
Frontend: HTML5, CSS3, ReactJS
Backend: Node.js, Flask, REST API
Database: SQL, MySQL, MongoDB
Tools: Git, Docker

Projects
Career Recommendation App built with Python Flask and ReactJS.

Internships
Backend Developer Intern at TechCorp (3 months) - built REST APIs with SQL.
"""


def test_pdf_extraction_and_validation():
    pdf_bytes = make_text_pdf_bytes(SAMPLE_RESUME_TEXT)
    res = validate_and_extract_pdf(pdf_bytes, "priya_resume.pdf", 5 * 1024 * 1024)
    assert res["extraction_status"] == "processed"
    assert res["page_count"] == 1
    assert "ReactJS" in res["extracted_text"]

    # Non-PDF rejected
    with pytest.raises(ResumeValidationError, match="Only PDF"):
        validate_and_extract_pdf(b"hello world", "resume.txt", 1024 * 1024)

    # Fake PDF header rejected
    with pytest.raises(ResumeValidationError, match="Invalid file content"):
        validate_and_extract_pdf(b"not really a pdf", "resume.pdf", 1024 * 1024)

    # Corrupted PDF rejected
    with pytest.raises(ResumeValidationError, match="corrupted"):
        validate_and_extract_pdf(b"%PDF-1.4 corrupted garbage bytes", "bad.pdf", 1024 * 1024)

    # Empty PDF bytes rejected
    with pytest.raises(ResumeValidationError, match="empty"):
        validate_and_extract_pdf(b"", "empty.pdf", 1024 * 1024)

    # Scanned image PDF reports OCR notice
    img_pdf = make_image_only_pdf_bytes()
    ocr_res = validate_and_extract_pdf(img_pdf, "scanned.pdf", 5 * 1024 * 1024)
    assert ocr_res["extraction_status"] == "needs_ocr"
    assert "OCR" in ocr_res["status_message"]


def test_skill_extraction_accuracy_and_java_disambiguation():
    analysis = analyze_resume_text(SAMPLE_RESUME_TEXT)
    names = {s["name"] for s in analysis["skills"]}
    assert "Python" in names
    assert "JavaScript" in names
    assert "Java" not in names  # MUST NOT falsely trigger from "JavaScript"
    assert "C++" in names
    assert "React" in names     # normalized from ReactJS
    assert "HTML" in names      # normalized from HTML5
    assert "CSS" in names       # normalized from CSS3
    assert "Node.js" in names
    assert "SQL" in names
    assert "Flask" in names
    assert "REST API" in names
    assert len(analysis["projects"]) >= 1
    assert len(analysis["internships"]) >= 1
    assert len(analysis["education"]) >= 1


def test_resume_upload_and_manual_skill_workflow(client):
    register_and_login(client, "bob@example.com")
    pdf_bytes = make_text_pdf_bytes(SAMPLE_RESUME_TEXT)
    resp = client.post(
        "/resume/upload",
        data={"resume": (io.BytesIO(pdf_bytes), "bob_cv.pdf")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b"Resume Analysis" in resp.data
    assert b"React" in resp.data

    # Manual skill addition with alias normalization and duplicate prevention
    add_res = client.post("/api/skills/add", json={"skill_name": "reactjs"})
    assert add_res.status_code == 200
    payload = add_res.get_json()
    assert payload["success"] is True
    assert payload["skill"]["name"] == "React"
    assert payload["created"] is False  # Already extracted from resume!

    # Unknown custom skill added cleanly with honest question availability warning
    custom_res = client.post("/api/skills/add", json={"skill_name": "Power BI"})
    assert custom_res.status_code == 200
    cp = custom_res.get_json()
    assert cp["success"] is True
    assert cp["skill"]["question_count"] == 0
    assert "No built-in questions" in cp["message"]

    # Confirm invalid skill chars rejected
    bad_res = client.post("/api/skills/add", json={"skill_name": "!!!bad<script>"})
    assert bad_res.status_code == 400
