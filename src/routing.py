"""Turn a classification decision into a safe department route."""

from __future__ import annotations


def build_route(
    ticket: dict,
    classification: dict,
    categories: dict,
    config: dict,
) -> dict:
    decision = classification["decision"]
    top = classification.get("suggested_category")
    if decision == "auto_route":
        route = {
            "category_id": top["category_id"],
            "category_name": top["category_name"],
            "department": top["department"],
            "status": "routed",
            "source": "classifier",
            "suggested_category_id": top["category_id"],
            "suggested_department": top["department"],
            "review_required": False,
        }
    elif decision == "needs_review":
        route = {
            "category_id": None,
            "category_name": None,
            "department": config["routing"]["review_department"],
            "status": "needs_review",
            "source": "classifier",
            "suggested_category_id": top["category_id"] if top else None,
            "suggested_department": top["department"] if top else None,
            "review_required": True,
        }
    else:
        route = {
            "category_id": None,
            "category_name": None,
            "department": categories["fallback"]["department"],
            "status": "needs_followup",
            "source": "classifier",
            "suggested_category_id": top["category_id"] if top else None,
            "suggested_department": top["department"] if top else None,
            "review_required": True,
        }

    route["priority"] = _priority(ticket, top)
    route["route_reason"] = classification["explanation"]
    return route


def build_review_state(route: dict) -> dict:
    required = bool(route["review_required"])
    return {
        "required": required,
        "status": "pending" if required else "not_required",
        "reviewer": None,
        "note": "",
        "resolved_at": None,
    }


def _priority(ticket: dict, top: dict | None) -> str:
    urgency = ticket.get("urgency", "normal")
    if urgency == "urgent":
        return "urgent"
    if urgency == "high":
        return "high"
    if top and top.get("category_id") == "safety":
        return "high"
    return "normal"
