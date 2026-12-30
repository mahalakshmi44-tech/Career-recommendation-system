"""Resume text analysis: skill dictionary + alias NLP matching and section extraction."""

from __future__ import annotations

import re
from collections import defaultdict
from data.skills_catalog import SKILL_CATALOG


def _compile_skill_patterns():
    """Compile boundary-aware regex patterns for skills and aliases (handles C++, C#, Node.js, etc.)."""
    compiled = []
    for item in SKILL_CATALOG:
        canonical = item["name"]
        terms = [canonical] + list(item.get("aliases", []))
        patterns = []
        for term in terms:
            escaped = re.escape(term.strip())
            # Special safe boundaries for symbols like C, C++, C#
            if term.lower() == "c":
                pat = re.compile(r"(?<![A-Za-z0-9_+#])C(?![A-Za-z0-9_+#])")
            elif term.lower() in {"c++", "c#"}:
                pat = re.compile(r"(?<![A-Za-z0-9_])" + escaped + r"(?![A-Za-z0-9_])", re.IGNORECASE)
            elif term.lower() in {"r"}:
                pat = re.compile(r"(?<![A-Za-z0-9_])R(?![A-Za-z0-9_])")
            elif term.lower() == "rest":
                pat = re.compile(r"\bRESTful?\b", re.IGNORECASE)
            elif term.lower() == "spring":
                pat = re.compile(r"\bSpring(?:\s+Boot|\s+Framework|\s+MVC)?\b", re.IGNORECASE)
            else:
                pat = re.compile(r"(?<![A-Za-z0-9_])" + escaped + r"(?![A-Za-z0-9_])", re.IGNORECASE)
            patterns.append(pat)
        compiled.append((canonical, item["category"], patterns))
    return compiled


_COMPILED_PATTERNS = _compile_skill_patterns()

SECTION_HEADERS = {
    "projects": re.compile(r"^\s*(?:academic\s+)?projects?\s*[:\-]?\s*$", re.IGNORECASE),
    "internships": re.compile(r"^\s*(?:internships?|work\s+experience|experience|training)\s*[:\-]?\s*$", re.IGNORECASE),
    "education": re.compile(r"^\s*(?:education|academic\s+details|qualifications?)\s*[:\-]?\s*$", re.IGNORECASE),
    "skills": re.compile(r"^\s*(?:technical\s+)?skills?(?:\s+summary)?\s*[:\-]?\s*$", re.IGNORECASE),
    "other": re.compile(
        r"^\s*(?:summary|objective|profile|certifications?|achievements?|awards?|languages?|interests?|hobbies?|references?|declaration)\s*[:\-]?\s*$",
        re.IGNORECASE,
    ),
}


def extract_sections(text: str) -> dict[str, list[str]]:
    """Segment resume lines into Projects, Internships/Experience, Education, and Skills."""
    sections: dict[str, list[str]] = defaultdict(list)
    current = None
    for raw_line in (text or "").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        matched_header = None
        if len(line) <= 45:
            for key, regex in SECTION_HEADERS.items():
                if regex.match(line):
                    matched_header = key
                    break
        if matched_header:
            current = matched_header if matched_header != "other" else None
            continue
        if current:
            sections[current].append(line)
    return {
        "projects": sections.get("projects", [])[:25],
        "internships": sections.get("internships", [])[:25],
        "education": sections.get("education", [])[:15],
    }


def extract_skills_from_text(text: str) -> list[dict]:
    """Identify technical skills with category and match count using normalized regex matching."""
    if not text or not text.strip():
        return []

    found = []
    for canonical, category, patterns in _COMPILED_PATTERNS:
        hits = 0
        for pat in patterns:
            hits += len(pat.findall(text))
        if hits > 0:
            found.append({
                "name": canonical,
                "category": category,
                "mentions": hits,
            })

    # Avoid false positive: if "JavaScript" matched and "Java" only appears inside "JavaScript", re-check Java
    cleaned = []
    for item in found:
        if item["name"] == "Java":
            standalone_java = re.findall(r"(?<![A-Za-z0-9_])Java(?!Script|\s*Script)(?![A-Za-z0-9_])", text, re.IGNORECASE)
            if not standalone_java:
                continue
            item["mentions"] = len(standalone_java)
        cleaned.append(item)

    cleaned.sort(key=lambda x: (x["category"], -x["mentions"], x["name"]))
    return cleaned


def analyze_resume_text(text: str) -> dict:
    """Return full structured resume analysis dictionary."""
    skills = extract_skills_from_text(text)
    sections = extract_sections(text)

    skills_by_category: dict[str, list[str]] = defaultdict(list)
    for sk in skills:
        skills_by_category[sk["category"]].append(sk["name"])

    word_count = len((text or "").split())
    return {
        "word_count": word_count,
        "skills": skills,
        "skills_by_category": dict(skills_by_category),
        "skill_count": len(skills),
        "projects": sections["projects"],
        "internships": sections["internships"],
        "education": sections["education"],
    }
