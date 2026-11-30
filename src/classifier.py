"""Deterministic category-prompt scoring and confidence decisions."""

from __future__ import annotations

from .text_processing import contains_phrase, normalize_text


def classify_ticket(ticket: dict, categories: dict, config: dict) -> dict:
    """Score every category and return an explainable routing decision."""
    settings = config["classification"]
    combined = f"{ticket['subject']} {ticket['body']}"
    normalized = normalize_text(combined)

    results: list[dict] = []
    for category in categories["categories"]:
        signals = _matched_signals(category, normalized, settings)
        raw_score = sum(signal["weight"] for signal in signals)
        score = max(0, raw_score)
        results.append(
            {
                "category_id": category["id"],
                "category_name": category["name"],
                "department": category["department"],
                "prompt": category["prompt"],
                "score": score,
                "matched_signals": signals,
            }
        )

    results.sort(key=lambda item: (-item["score"], item["category_id"]))
    total_score = sum(item["score"] for item in results)
    for item in results:
        item["share"] = round(item["score"] / total_score, 3) if total_score else 0.0

    top = results[0]
    second = results[1] if len(results) > 1 else None
    top_score = top["score"]
    second_score = second["score"] if second else 0
    separation = top_score / total_score if total_score else 0.0
    evidence = min(1.0, top_score / settings["evidence_scale"])
    confidence = round(
        (settings["separation_weight"] * separation)
        + (settings["evidence_weight"] * evidence),
        3,
    )
    margin = (
        round((top_score - second_score) / top_score, 3) if top_score else 0.0
    )
    decision, reason = _decision(
        top_score,
        confidence,
        margin,
        top,
        second,
        settings,
    )
    label = (
        "high"
        if confidence >= settings["auto_route_threshold"]
        else "medium"
        if confidence >= settings["review_threshold"]
        else "low"
    )

    suggested = top if top_score > 0 else None
    return {
        "decision": decision,
        "confidence": confidence,
        "confidence_label": label,
        "margin": margin,
        "separation": round(separation, 3),
        "evidence": round(evidence, 3),
        "review_required": decision != "auto_route",
        "suggested_category": _brief_category(suggested) if suggested else None,
        "alternative_categories": [
            _brief_category(item)
            for item in results[1:4]
            if item["score"] > 0
        ],
        "scores": results,
        "thresholds": {
            "auto_route": settings["auto_route_threshold"],
            "review": settings["review_threshold"],
            "minimum_margin": settings["minimum_margin"],
        },
        "formula": (
            f"confidence = {settings['separation_weight']:g} * category_separation + "
            f"{settings['evidence_weight']:g} * min(1, top_score / evidence_scale)"
        ),
        "explanation": reason,
    }


def _matched_signals(category: dict, normalized: str, settings: dict) -> list[dict]:
    """Return unique weighted signals, preferring the strongest kind."""
    matched: dict[str, dict] = {}
    groups = (
        ("phrase", category["phrases"], settings["phrase_weight"]),
        ("keyword", category["keywords"], settings["keyword_weight"]),
        ("negative", category["negative_phrases"], settings["negative_weight"]),
    )
    for kind, terms, weight in groups:
        for term in terms:
            if not contains_phrase(normalized, term):
                continue
            normalized_term = normalize_text(term)
            key = (
                f"negative:{normalized_term}"
                if kind == "negative"
                else normalized_term
            )
            current = matched.get(key)
            if current is None or weight > current["weight"]:
                matched[key] = {
                    "kind": kind,
                    "text": term,
                    "weight": weight,
                }
    return sorted(
        matched.values(),
        key=lambda item: (-item["weight"], item["kind"], item["text"]),
    )


def _brief_category(category: dict) -> dict:
    return {
        "category_id": category["category_id"],
        "category_name": category["category_name"],
        "department": category["department"],
        "score": category["score"],
        "share": category["share"],
    }


def _decision(
    top_score: int,
    confidence: float,
    margin: float,
    top: dict,
    second: dict | None,
    settings: dict,
) -> tuple[str, str]:
    auto = settings["auto_route_threshold"]
    review = settings["review_threshold"]
    minimum_margin = settings["minimum_margin"]

    if top_score == 0:
        return (
            "needs_followup",
            "No category-specific signals were found, so the ticket falls back "
            "to Helpdesk Triage with follow-up questions.",
        )
    if confidence >= auto and margin >= minimum_margin:
        return (
            "auto_route",
            f"{top['category_name']} reached confidence {confidence:.3f} "
            f"with a category margin of {margin:.3f}, so it can be routed automatically.",
        )
    if confidence >= review:
        runner_up = (
            f" The next best category is {second['category_name']}."
            if second and second["score"] > 0
            else ""
        )
        return (
            "needs_review",
            f"{top['category_name']} is the best match at confidence "
            f"{confidence:.3f}, but automatic routing requires confidence >= "
            f"{auto:.2f} and margin >= {minimum_margin:.2f}.{runner_up}",
        )
    return (
        "needs_followup",
        f"The best match, {top['category_name']}, has confidence {confidence:.3f}, "
        f"below the review threshold {review:.2f}. Ask follow-up questions before routing.",
    )
