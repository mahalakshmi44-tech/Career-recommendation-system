"""Optional environment-configured LLM question generation for unknown custom skills.

If LLM_API_KEY is not set, returns a clear unavailable message so the application
never pretends to support unknown skills with fake or unrelated questions.
"""

from __future__ import annotations

import json
import requests
from flask import current_app
from database import db
from models import Question, Skill


def is_llm_configured() -> bool:
    return bool(current_app.config.get("LLM_API_KEY"))


def _validate_generated_questions(items: list) -> list[dict]:
    valid = []
    for item in items:
        if not isinstance(item, dict):
            continue
        req = ["question_text", "option_a", "option_b", "option_c", "option_d", "correct_answer"]
        if not all(isinstance(item.get(k), str) and item.get(k).strip() for k in req):
            continue
        ans = item["correct_answer"].strip().upper()
        if ans not in {"A", "B", "C", "D"}:
            continue
        valid.append({
            "question_text": item["question_text"].strip(),
            "option_a": item["option_a"].strip()[:340],
            "option_b": item["option_b"].strip()[:340],
            "option_c": item["option_c"].strip()[:340],
            "option_d": item["option_d"].strip()[:340],
            "correct_answer": ans,
            "explanation": str(item.get("explanation", "")).strip(),
            "difficulty_level": "fresher",
        })
    return valid


def generate_questions_for_skill(skill: Skill, count: int = 5) -> dict:
    """Attempt to generate and persist validated MCQs via configured LLM API."""
    api_key = current_app.config.get("LLM_API_KEY", "").strip()
    if not api_key:
        return {
            "success": False,
            "message": (
                f"Questions are currently unavailable for '{skill.name}'. "
                "Configure LLM_API_KEY in your environment (.env) to enable dynamic generation for custom skills."
            ),
            "created": 0,
        }

    api_url = current_app.config.get("LLM_API_URL", "https://api.openai.com/v1/chat/completions")
    model = current_app.config.get("LLM_MODEL", "gpt-4o-mini")

    prompt = (
        f"Generate {count} fresher-level technical multiple-choice questions specifically about '{skill.name}'. "
        "Respond strictly with a JSON object of shape: "
        '{"questions": [{"question_text": "...", "option_a": "...", "option_b": "...", '
        '"option_c": "...", "option_d": "...", "correct_answer": "A|B|C|D", "explanation": "..."}]}.'
    )

    try:
        resp = requests.post(
            api_url,
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={
                "model": model,
                "messages": [
                    {"role": "system", "content": "You are a technical interviewer returning strict JSON."},
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.4,
            },
            timeout=25,
        )
        resp.raise_for_status()
        raw_content = resp.json()["choices"][0]["message"]["content"]
        # Strip optional markdown fences
        cleaned = raw_content.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.strip("`").lstrip("json").strip()
        parsed = json.loads(cleaned)
        items = parsed.get("questions", []) if isinstance(parsed, dict) else []
        validated = _validate_generated_questions(items)
        if not validated:
            return {
                "success": False,
                "message": f"LLM response for '{skill.name}' failed validation. No questions were saved.",
                "created": 0,
            }

        created = 0
        for qd in validated:
            db.session.add(
                Question(
                    skill_id=skill.id,
                    question_text=qd["question_text"],
                    option_a=qd["option_a"],
                    option_b=qd["option_b"],
                    option_c=qd["option_c"],
                    option_d=qd["option_d"],
                    correct_answer=qd["correct_answer"],
                    explanation=qd["explanation"],
                    difficulty_level="fresher",
                    source="llm_generated",
                )
            )
            created += 1
        db.session.commit()
        return {
            "success": True,
            "message": f"Generated {created} validated questions for '{skill.name}'.",
            "created": created,
        }
    except Exception as exc:
        return {
            "success": False,
            "message": f"Unable to generate questions for '{skill.name}' from external LLM API: {exc}",
            "created": 0,
        }
