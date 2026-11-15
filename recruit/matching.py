"""One deterministic scoring implementation shared by both role dashboards."""


def normalize_skills(skills):
    return {skill.strip().lower() for skill in skills if isinstance(skill, str) and skill.strip()}


def match_score(candidate_skills, required_skills):
    candidate = normalize_skills(candidate_skills)
    required = normalize_skills(required_skills)
    return 100 if not required else (100 * len(candidate & required)) // len(required)
