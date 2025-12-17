"""
agents/sales_agent.py
Enhanced Sales Agent with better error handling
"""

from datetime import datetime, timedelta
from dateutil import parser as dateparser

from utils.scraping import fetch_html, html_to_text
from utils.llm_utils import summarize_rfp_text
from db import rfps_collection


def _parse_deadline_to_iso(deadline_str: str | None) -> str | None:
    """Try converting a natural-language date to ISO (for sorting/filtering)."""
    if not deadline_str:
        return None
    try:
        dt = dateparser.parse(deadline_str, dayfirst=True, fuzzy=True)
        return dt.isoformat()
    except Exception:
        return None


def _recalculate_top3():
    """
    Automatically select Top 3 RFPs and mark them as SENT_TO_TECHNICAL
    based on:
    - submission_deadline within next 90 days (highest priority)
    - then by earliest deadline
    - fallback: created_at newest first
    """
    all_docs = list(rfps_collection.find())
    if not all_docs:
        return

    now = datetime.utcnow()
    within_3_months = now + timedelta(days=90)

    def score(doc):
        created_raw = doc.get("created_at")
        try:
            created_at = datetime.fromisoformat(created_raw) if created_raw else now
        except Exception:
            created_at = now

        deadline_iso = doc.get("submission_deadline")
        deadline = None
        if deadline_iso:
            try:
                deadline = datetime.fromisoformat(deadline_iso)
            except Exception:
                deadline = None

        # category: 0 = within 3 months, 1 = has deadline but outside, 2 = no deadline
        if deadline and now <= deadline <= within_3_months:
            category = 0
            key_time = deadline
        elif deadline:
            category = 1
            key_time = deadline
        else:
            category = 2
            key_time = created_at  # fallback

        # lower category is better, earlier date is better
        return (category, key_time)

    # sort by our scoring function
    sorted_docs = sorted(all_docs, key=score)
    top3_ids = [doc["_id"] for doc in sorted_docs[:3]]

    # reset all to DETECTED and not-top
    rfps_collection.update_many({}, {"$set": {"status": "DETECTED", "is_top": False}})

    # mark top3 as sent to technical
    rfps_collection.update_many(
        {"_id": {"$in": top3_ids}},
        {"$set": {"status": "SENT_TO_TECHNICAL", "is_top": True}},
    )


def process_rfp_url(url: str) -> dict:
    """
    Sales Agent pipeline:
    - Fetch HTML
    - Convert to text
    - LLM summarization to structured fields
    - Store in MongoDB
    - Recompute Top 3 and mark them SENT_TO_TECHNICAL automatically
    """
    # 1. Scrape page
    html = fetch_html(url)
    text = html_to_text(html)

    # 2. LLM structured summary
    summary = summarize_rfp_text(text)

    # 3. Parse deadline into ISO format for sorting
    deadline_iso = _parse_deadline_to_iso(summary.get("submission_deadline"))

    # 4. Build DB document
    rfp_doc = {
        "url": url,
        "buyer_name": summary.get("buyer_name"),
        "project_title": summary.get("project_title") or "Untitled RFP",
        "scope_short": summary.get("scope_short"),
        "submission_deadline": deadline_iso,                    # for sorting / filters
        "submission_deadline_text": summary.get("submission_deadline"),  # original date text
        "budget": summary.get("budget"),
        "status": "DETECTED",
        "is_top": False,
        "created_at": datetime.utcnow().isoformat(),
    }

    # 5. Insert into MongoDB
    inserted = rfps_collection.insert_one(rfp_doc)
    rfp_doc["_id"] = inserted.inserted_id

    # 6. Recompute & mark Top 3 automatically
    _recalculate_top3()

    return rfp_doc