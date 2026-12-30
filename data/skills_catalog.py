import re

# Consistent numerical skill features used by the K-Means clustering model.
# Every feature here has a full fresher-level question bank (10+ MCQs each).
CORE_ML_FEATURES = [
    "Java",
    "Python",
    "JavaScript",
    "HTML",
    "CSS",
    "React",
    "SQL",
    "Node.js",
]

# Initial skill dictionary organized by category (matches Master Prompt Section 8 + extended role skills)
SKILL_CATALOG = [
    # Programming
    {"name": "Python", "category": "Programming", "aliases": ["python3", "python 3", "py"], "core": True},
    {"name": "Java", "category": "Programming", "aliases": ["core java", "java se", "java 8", "java 11", "java 17"], "core": True},
    {"name": "C", "category": "Programming", "aliases": ["c language", "c programming", "ansi c"], "core": False},
    {"name": "C++", "category": "Programming", "aliases": ["cpp", "c plus plus"], "core": False},
    {"name": "JavaScript", "category": "Programming", "aliases": ["js", "es6", "es6+", "ecmascript", "vanilla js"], "core": True},
    {"name": "TypeScript", "category": "Programming", "aliases": ["ts"], "core": False},
    {"name": "PHP", "category": "Programming", "aliases": ["php7", "php8"], "core": False},
    {"name": "C#", "category": "Programming", "aliases": ["csharp", "c sharp", ".net c#"], "core": False},
    {"name": "OOP", "category": "Programming", "aliases": ["object oriented programming", "object-oriented programming", "oops"], "core": False},
    {"name": "Data Structures", "category": "Programming", "aliases": ["dsa", "data structures and algorithms"], "core": False},
    # Frontend
    {"name": "HTML", "category": "Frontend", "aliases": ["html5", "html 5"], "core": True},
    {"name": "CSS", "category": "Frontend", "aliases": ["css3", "css 3", "cascading style sheets"], "core": True},
    {"name": "Bootstrap", "category": "Frontend", "aliases": ["bootstrap5", "bootstrap 5", "bootstrap 4"], "core": False},
    {"name": "React", "category": "Frontend", "aliases": ["reactjs", "react.js", "react js"], "core": True},
    {"name": "Angular", "category": "Frontend", "aliases": ["angularjs", "angular 2+"], "core": False},
    {"name": "Vue.js", "category": "Frontend", "aliases": ["vue", "vuejs", "vue 3"], "core": False},
    {"name": "Tailwind CSS", "category": "Frontend", "aliases": ["tailwind", "tailwindcss"], "core": False},
    # Backend
    {"name": "Node.js", "category": "Backend", "aliases": ["node", "nodejs", "node js"], "core": True},
    {"name": "Express.js", "category": "Backend", "aliases": ["express", "expressjs", "express js"], "core": False},
    {"name": "Django", "category": "Backend", "aliases": ["django rest", "drf", "django framework"], "core": False},
    {"name": "Flask", "category": "Backend", "aliases": ["flask framework", "python flask"], "core": False},
    {"name": "Spring Boot", "category": "Backend", "aliases": ["springboot", "spring framework", "spring"], "core": False},
    {"name": "REST API", "category": "Backend", "aliases": ["rest apis", "restful api", "restful apis", "rest"], "core": False},
    # Database
    {"name": "SQL", "category": "Database", "aliases": ["structured query language", "rdbms", "sql queries"], "core": True},
    {"name": "MySQL", "category": "Database", "aliases": ["my sql"], "core": False},
    {"name": "PostgreSQL", "category": "Database", "aliases": ["postgres", "psql"], "core": False},
    {"name": "MongoDB", "category": "Database", "aliases": ["mongo", "mongo db"], "core": False},
    {"name": "SQLite", "category": "Database", "aliases": ["sqlite3"], "core": False},
    # Developer Tools
    {"name": "Git", "category": "Tools", "aliases": ["git vcs", "version control"], "core": False},
    {"name": "GitHub", "category": "Tools", "aliases": ["git hub"], "core": False},
    {"name": "Docker", "category": "Tools", "aliases": ["docker container", "containers"], "core": False},
    {"name": "VS Code", "category": "Tools", "aliases": ["vscode", "visual studio code"], "core": False},
    {"name": "AWS", "category": "Tools", "aliases": ["amazon web services"], "core": False},
    {"name": "Linux", "category": "Tools", "aliases": ["ubuntu", "bash", "shell scripting"], "core": False},
    # Data and ML
    {"name": "NumPy", "category": "Data & ML", "aliases": ["numpy"], "core": False},
    {"name": "Pandas", "category": "Data & ML", "aliases": ["pandas"], "core": False},
    {"name": "Matplotlib", "category": "Data & ML", "aliases": ["matplotlib"], "core": False},
    {"name": "Scikit-learn", "category": "Data & ML", "aliases": ["sklearn", "scikit learn", "sci-kit learn"], "core": False},
    {"name": "TensorFlow", "category": "Data & ML", "aliases": ["tensorflow", "tf"], "core": False},
    {"name": "Data Visualization", "category": "Data & ML", "aliases": ["data viz", "seaborn", "chart.js", "charts"], "core": False},
    {"name": "Statistics", "category": "Data & ML", "aliases": ["probability and statistics", "statistical analysis"], "core": False},
    {"name": "Power BI", "category": "Data & ML", "aliases": ["powerbi", "microsoft power bi"], "core": False},
]


def normalize_skill_key(raw: str) -> str:
    """Normalize a skill label for duplicate detection and alias matching."""
    text = (raw or "").strip().lower()
    text = re.sub(r"\s+", " ", text)
    return text


# Build canonical lookup map from normalized names and aliases
ALIAS_TO_CANONICAL = {}
CATALOG_BY_NAME = {}
for item in SKILL_CATALOG:
    CATALOG_BY_NAME[item["name"]] = item
    ALIAS_TO_CANONICAL[normalize_skill_key(item["name"])] = item["name"]
    for alias in item.get("aliases", []):
        ALIAS_TO_CANONICAL[normalize_skill_key(alias)] = item["name"]


def resolve_skill_name(raw_name: str) -> str:
    """Resolve aliases like 'reactjs' -> 'React', 'js' -> 'JavaScript', else clean title."""
    cleaned = re.sub(r"\s+", " ", (raw_name or "").strip())
    if not cleaned:
        return ""
    key = normalize_skill_key(cleaned)
    if key in ALIAS_TO_CANONICAL:
        return ALIAS_TO_CANONICAL[key]
    return cleaned
