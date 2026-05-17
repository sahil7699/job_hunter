"""
job_hunter.py
Finds SDET job openings at target companies using:
  - SerpAPI  → Google Jobs (most comprehensive, 100 free/day)
  - JSearch  → LinkedIn + Indeed + Glassdoor aggregate (200 free/month)
No hardcoded ATS URLs. Works regardless of which ATS a company uses.
"""

import os
import json
import hashlib
import logging
import requests
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv

from resume_matcher import ResumeMatcher
from notifier import Notifier

# ─── Setup ───────────────────────────────────────────────────────────────────
load_dotenv()
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler("job_hunter.log"),
        logging.StreamHandler()
    ]
)
log = logging.getLogger(__name__)

SEEN_JOBS_FILE = "seen_jobs.json"
RESUME_PATH    = os.getenv("RESUME_PATH", "resume.pdf")

SERPAPI_KEY  = os.getenv("SERPAPI_KEY", "")
JSEARCH_KEY  = os.getenv("JSEARCH_KEY", "")   # RapidAPI key

# ─── Target companies ─────────────────────────────────────────────────────────
# Just names — no ATS URLs needed. APIs handle the rest.
TARGET_COMPANIES = [
    "Zscaler",
    "Netskope",
    "Palo Alto Networks",
    "Akamai",
    "Okta",
    "CrowdStrike",
    "SentinelOne",
    "Cloudflare",
    "Fortinet",
    "Tenable",
    "Cisco",
    "Qualys",
    "Rubrik",
    "Wiz",
    "Lacework",
]

# SDET search terms cycled across companies
SEARCH_TERMS = [
    "SDET",
    "Software Engineer in Test",
    "Test Automation Engineer",
    "QA Automation Engineer",
]


# ─── Deduplication helpers ────────────────────────────────────────────────────

def load_seen() -> set:
    if Path(SEEN_JOBS_FILE).exists():
        with open(SEEN_JOBS_FILE) as f:
            return set(json.load(f))
    return set()


def save_seen(seen: set):
    with open(SEEN_JOBS_FILE, "w") as f:
        json.dump(list(seen), f, indent=2)


def make_id(company: str, title: str, url: str) -> str:
    return hashlib.md5(f"{company}:{title}:{url}".encode()).hexdigest()


# ─── Source 1: SerpAPI — Google Jobs ─────────────────────────────────────────

def fetch_serpapi(company: str, search_term: str) -> list[dict]:
    """
    Queries Google Jobs via SerpAPI.
    Free tier: 100 searches/day.
    Sign up: https://serpapi.com
    """
    if not SERPAPI_KEY:
        return []

    jobs = []
    try:
        params = {
            "engine":   "google_jobs",
            "q":        f"{search_term} {company}",
            "hl":       "en",
            "api_key":  SERPAPI_KEY,
        }
        resp = requests.get(
            "https://serpapi.com/search",
            params=params,
            timeout=15
        )
        resp.raise_for_status()
        data = resp.json()

        for job in data.get("jobs_results", []):
            # Only include if it's actually from our target company
            employer = job.get("company_name", "")
            if company.lower() not in employer.lower():
                continue

            # Extract best apply link
            url = ""
            for ext in job.get("apply_options", []):
                url = ext.get("link", "")
                if url:
                    break
            if not url:
                url = job.get("share_link", "")

            jobs.append({
                "company":  employer,
                "title":    job.get("title", ""),
                "location": job.get("location", "Not specified"),
                "url":      url,
                "posted":   job.get("detected_extensions", {}).get("posted_at", "N/A"),
                "source":   "Google Jobs",
                "description": job.get("description", ""),
            })

    except Exception as e:
        log.warning(f"[SerpAPI] {company} / '{search_term}' failed: {e}")

    return jobs


# ─── Source 2: JSearch (RapidAPI) — LinkedIn + Indeed + Glassdoor ────────────

def fetch_jsearch(company: str, search_term: str) -> list[dict]:
    """
    Queries JSearch API which aggregates LinkedIn, Indeed, Glassdoor.
    Free tier: 200 requests/month.
    Sign up: https://rapidapi.com/letscrape-6bRBa3QguO5/api/jsearch
    """
    if not JSEARCH_KEY:
        return []

    jobs = []
    try:
        headers = {
            "X-RapidAPI-Key":  JSEARCH_KEY,
            "X-RapidAPI-Host": "jsearch.p.rapidapi.com",
        }
        params = {
            "query":          f"{search_term} at {company}",
            "page":           "1",
            "num_pages":      "1",
            "date_posted":    "week",   # only recent jobs
        }
        resp = requests.get(
            "https://jsearch.p.rapidapi.com/search",
            headers=headers,
            params=params,
            timeout=15
        )
        resp.raise_for_status()
        data = resp.json()

        for job in data.get("data", []):
            employer = job.get("employer_name", "")
            if company.lower() not in employer.lower():
                continue

            jobs.append({
                "company":  employer,
                "title":    job.get("job_title", ""),
                "location": (
                    job.get("job_city", "") + ", " + job.get("job_country", "")
                ).strip(", "),
                "url":      job.get("job_apply_link", job.get("job_url", "")),
                "posted":   job.get("job_posted_at_datetime_utc", "")[:10],
                "source":   job.get("job_publisher", "JSearch"),
                "description": job.get("job_description", ""),
            })

    except Exception as e:
        log.warning(f"[JSearch] {company} / '{search_term}' failed: {e}")

    return jobs


# ─── Dedup within a run ───────────────────────────────────────────────────────

def dedup_jobs(jobs: list[dict]) -> list[dict]:
    """Remove duplicate jobs within the same batch (same title + company)."""
    seen_titles = set()
    unique = []
    for job in jobs:
        key = f"{job['company'].lower()}:{job['title'].lower()}"
        if key not in seen_titles:
            seen_titles.add(key)
            unique.append(job)
    return unique


# ─── Main ─────────────────────────────────────────────────────────────────────

def run():
    log.info("=" * 60)
    log.info(f"SDET Job Hunter — {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    if not SERPAPI_KEY and not JSEARCH_KEY:
        log.error(
            "No API keys configured!\n"
            "Set SERPAPI_KEY and/or JSEARCH_KEY in your .env file.\n"
            "See README.md for signup links."
        )
        return

    seen     = load_seen()
    matcher  = ResumeMatcher(RESUME_PATH)
    notifier = Notifier()

    all_new_jobs = []

    for company in TARGET_COMPANIES:
        company_jobs = []

        for term in SEARCH_TERMS:
            log.info(f"  🔍 '{term}' @ {company}")

            # Query both sources
            serpapi_jobs = fetch_serpapi(company, term)
            jsearch_jobs = fetch_jsearch(company, term)
            company_jobs.extend(serpapi_jobs + jsearch_jobs)

        # Deduplicate within this company
        company_jobs = dedup_jobs(company_jobs)

        for job in company_jobs:
            if not job["title"] or not job["url"]:
                continue

            jid = make_id(job["company"], job["title"], job["url"])
            if jid in seen:
                continue  # already notified

            score = matcher.score(job["title"], job.get("description", ""))
            job["match_score"] = score
            job["_id"] = jid

            all_new_jobs.append(job)
            seen.add(jid)
            log.info(
                f"  ✅ [{job['company']}] {job['title']} "
                f"| {job['location']} | match: {score}% | via {job['source']}"
            )

    # Sort best matches first
    all_new_jobs.sort(key=lambda j: j["match_score"], reverse=True)

    if all_new_jobs:
        log.info(f"\n📬 Sending {len(all_new_jobs)} new job(s)...")
        notifier.send(all_new_jobs)
        save_seen(seen)
        log.info("✅ Done. seen_jobs.json updated.")
    else:
        log.info("No new SDET jobs found today.")

    log.info("=" * 60)


if __name__ == "__main__":
    run()
