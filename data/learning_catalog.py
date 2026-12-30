# Rule-based learning improvement plans per skill and general fallback.

SKILL_LEARNING_PLANS = {
    "Java": {
        "topics": ["OOP principles", "Collections Framework", "Exception Handling", "Java 8 Streams & Lambdas", "Multithreading basics"],
        "action_steps": "Review encapsulation, inheritance, and polymorphism. Solve 15–20 fresher coding problems using ArrayList, HashMap, and try-catch blocks, then build a console or JDBC CRUD mini-project.",
    },
    "Python": {
        "topics": ["Data Structures (lists, dicts, sets)", "Functions & Decorators", "OOP in Python", "File Handling & Exceptions", "List Comprehensions & Generators"],
        "action_steps": "Practice writing clean modular Python scripts with functions and classes. Complete small automation tasks (CSV parsing, API requests) and solve beginner problems on dictionaries and slicing.",
    },
    "JavaScript": {
        "topics": ["ES6+ syntax (let/const, arrow functions)", "Scope & Closures", "Promises & Async/Await", "DOM Manipulation & Events", "Array methods (map, filter, reduce)"],
        "action_steps": "Build an interactive browser mini-app (task manager or quiz app) without frameworks. Practice fetching JSON APIs using async/await and handling errors cleanly.",
    },
    "HTML": {
        "topics": ["Semantic HTML5 tags", "Forms & Validation", "Accessibility (ARIA & alt)", "Tables & Media Elements", "Document structure & SEO basics"],
        "action_steps": "Create a multi-section portfolio page using semantic elements (<header>, <main>, <article>, <footer>) and an accessible registration form with native HTML5 validation.",
    },
    "CSS": {
        "topics": ["Box Model & Specificity", "Flexbox", "CSS Grid", "Responsive Design & Media Queries", "CSS Variables & Positioning"],
        "action_steps": "Recreate two responsive card/dashboard layouts using Flexbox and CSS Grid. Test across mobile, tablet, and desktop breakpoints without relying solely on a framework.",
    },
    "React": {
        "topics": ["JSX & Components", "Props & State", "Hooks (useState, useEffect)", "Conditional Rendering & Lists", "Forms & API Fetching"],
        "action_steps": "Build a small React app with reusable components, lifted state, and live API filtering. Focus on stable list keys, proper useEffect dependency arrays, and unidirectional data flow.",
    },
    "SQL": {
        "topics": ["SELECT, WHERE, ORDER BY", "JOINs (INNER, LEFT, RIGHT)", "GROUP BY & HAVING", "Subqueries & CTEs", "Normalization & Indexes"],
        "action_steps": "Practice 25 SQL queries on a sample HR or e-commerce schema covering multi-table JOINs, aggregate reporting, NULL handling, and basic indexing decisions.",
    },
    "Node.js": {
        "topics": ["Event Loop & Non-blocking I/O", "Modules (CommonJS & ESM)", "HTTP server & Express routing", "Middleware & Error Handling", "Environment variables & Async DB calls"],
        "action_steps": "Build a RESTful API with Node.js and Express supporting GET, POST, PUT, and DELETE endpoints with input validation and centralized error-handling middleware.",
    },
    "Spring Boot": {
        "topics": ["Dependency Injection & Beans", "REST Controllers", "Spring Data JPA", "Validation & Exception Handling", "Application Properties & Profiles"],
        "action_steps": "Build a RESTful backend service (e.g., student or task manager) with Spring Boot, JPA, and MySQL. Document and test endpoints using Postman.",
    },
    "REST API": {
        "topics": ["HTTP methods & status codes", "Resource-oriented URL design", "JSON payloads & validation", "Authentication basics (JWT/sessions)", "Pagination & error responses"],
        "action_steps": "Design an API contract for a small app, implement CRUD routes cleanly with proper 2xx/4xx/5xx status codes, and test every edge case.",
    },
    "Express.js": {
        "topics": ["Routing & Route Parameters", "Middleware Pipeline", "Request Validation", "Error Middleware", "CORS & Security Headers"],
        "action_steps": "Refactor a raw Node HTTP server into a modular Express app separating routes, controllers, and error handlers.",
    },
    "Django": {
        "topics": ["MVT Architecture", "Models & Migrations", "Views & URL Routing", "Django Templates & Forms", "Django REST Framework basics"],
        "action_steps": "Create a CRUD web app using Django ORM, forms, and authentication to solidify migrations and request/response flow.",
    },
    "Flask": {
        "topics": ["Blueprints & App Factory", "Routing & Jinja2 Templates", "SQLAlchemy ORM", "Flask-WTF Forms & CSRF", "RESTful JSON Endpoints"],
        "action_steps": "Organize a Flask project with Blueprints, SQLAlchemy models, input validation, and Pytest route tests.",
    },
    "Pandas": {
        "topics": ["Series & DataFrames", "Filtering & Indexing", "Handling Missing Values", "GroupBy Aggregations", "Merging & Joining Tables"],
        "action_steps": "Load a real CSV dataset, clean missing values, run groupby summaries, and export meaningful summary tables.",
    },
    "NumPy": {
        "topics": ["ndarrays & Shapes", "Vectorized Operations", "Indexing & Slicing", "Broadcasting", "Basic Statistics & Linear Algebra"],
        "action_steps": "Replace Python loops with vectorized NumPy operations for summary metrics, normalization, and matrix math.",
    },
    "Scikit-learn": {
        "topics": ["Train/Test Split", "Preprocessing & Scaling", "Pipelines", "Evaluation Metrics", "Clustering & Supervised Baselines"],
        "action_steps": "Build an end-to-end scikit-learn pipeline with StandardScaler, fit a baseline model, and inspect evaluation metrics carefully.",
    },
    "Data Visualization": {
        "topics": ["Choosing the Right Chart", "Bar/Line/Scatter/Histogram", "Labels, Legends & Scales", "Matplotlib / Seaborn basics", "Interactive Dashboarding (Chart.js)"],
        "action_steps": "Turn one cleaned dataset into 4 clear, properly labeled visualizations telling a concise story without clutter.",
    },
    "Statistics": {
        "topics": ["Mean, Median, Variance, Std Dev", "Probability Distributions", "Correlation vs Causation", "Sampling & Bias", "Hypothesis Testing basics"],
        "action_steps": "Review descriptive statistics and apply them to interpret skewed vs normal columns in a sample dataset.",
    },
    "OOP": {
        "topics": ["Classes & Objects", "Encapsulation", "Inheritance", "Polymorphism", "Abstraction & SOLID basics"],
        "action_steps": "Model a real-world domain (library or banking system) using clean classes, interfaces, and unit tests.",
    },
    "Bootstrap": {
        "topics": ["12-Column Grid System", "Responsive Breakpoints", "Flex & Spacing Utilities", "Forms & Navigation Components", "Cards, Modals & Tables"],
        "action_steps": "Convert a plain HTML page into a responsive mobile-first dashboard using Bootstrap 5 grid and utility classes.",
    },
    "MongoDB": {
        "topics": ["Document Model & BSON", "CRUD Operations", "Query Filters & Projections", "Indexing basics", "Aggregation Pipeline"],
        "action_steps": "Design collections for a blog or catalog app, practice insert/find/update/delete queries, and add an index on a frequently queried field.",
    },
}


def get_learning_plan(skill_name: str, gap_status: str = "unassessed", current_score=None, target_score: float = 70.0) -> dict:
    """Return structured rule-based learning topics and action steps for any skill."""
    plan = SKILL_LEARNING_PLANS.get(skill_name)
    if plan:
        return {
            "topics": plan["topics"],
            "action_steps": plan["action_steps"],
        }
    if gap_status == "weak" and current_score is not None:
        return {
            "topics": [f"{skill_name} core fundamentals", f"{skill_name} common pitfalls", f"Hands-on {skill_name} exercises", "Mini-project application"],
            "action_steps": (
                f"Your current {skill_name} score is {current_score:.0f}% (target {target_score:.0f}%). "
                f"Revisit core concepts, practice targeted interview exercises, and build a small applied example."
            ),
        }
    return {
        "topics": [f"{skill_name} fundamentals", f"{skill_name} tooling & setup", f"Core workflows in {skill_name}", "Guided mini-project"],
        "action_steps": (
            f"{skill_name} has not been assessed yet. Study official documentation basics, follow a short guided tutorial, "
            f"and complete a small project to demonstrate practical competency."
        ),
    }
