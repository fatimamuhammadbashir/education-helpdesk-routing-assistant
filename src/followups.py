"""Build targeted follow-up questions for uncertain tickets."""

from __future__ import annotations

from .categories import category_index


def build_follow_up_questions(
    ticket: dict,
    classification: dict,
    categories: dict,
    config: dict,
) -> list[str]:
    if classification["decision"] == "auto_route":
        return []

    limit = config["classification"]["max_followups"]
    by_id = category_index(categories)
    top = classification.get("suggested_category")
    alternatives = classification.get("alternative_categories", [])
    second = alternatives[0] if alternatives else None
    questions: list[str] = []
    seen: set[str] = set()

    def add(question: str) -> None:
        cleaned = question.strip()
        key = cleaned.casefold()
        if cleaned and key not in seen and len(questions) < limit:
            seen.add(key)
            questions.append(cleaned)

    if top and second:
        add(
            f"Is this request mainly about {top['category_name']} "
            f"or {second['category_name']}?"
        )
    elif top:
        add(f"Is this request related to {top['category_name']}?")

    if top:
        category = by_id.get(top["category_id"])
        if category:
            for question in category["follow_up_questions"]:
                add(question)
    if second:
        category = by_id.get(second["category_id"])
        if category:
            for question in category["follow_up_questions"][:1]:
                add(question)

    fallback = categories["fallback"]
    if not top:
        for question in fallback["questions"]:
            add(question)
    else:
        for question in fallback["questions"]:
            if len(questions) >= limit:
                break
            add(question)
        if not ticket.get("school"):
            add("Which school or office is involved?")

    return questions[:limit]
