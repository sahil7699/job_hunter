"""
resume_matcher.py
Reads your PDF resume, extracts skills using Claude AI,
and scores job listings against your actual profile.
"""

import os
import re
import json
import logging
import requests
from pathlib import Path

log = logging.getLogger(__name__)

# Fallback skill list if resume can't be read at all
DEFAULT_SDET_SKILLS = [
    "python", "java", "selenium", "pytest", "junit", "testng",
    "cypress", "playwright", "rest assured", "api testing", "postman",
    "jenkins", "github actions", "ci/cd", "docker", "kubernetes",
    "aws", "gcp", "azure", "performance testing", "jmeter", "k6",
    "bdd", "cucumber", "gherkin", "appium", "mobile testing",
    "sql", "mongodb", "linux", "bash", "git", "agile", "scrum",
    "test plan", "test strategy", "automation framework",
    "load testing", "security testing", "contract testing",
    "wiremock", "mock", "stub", "tdd"
]


class ResumeMatcher:
    def __init__(self, resume_path: str):
        self.skills: list[str] = []
        self.experience_years: int = 0
        self.resume_text: str = ""
        self.summary: str = ""
        self._load(resume_path)

    # ─── Loading ──────────────────────────────────────────────────────────────

    def _load(self, path: str):
        p = Path(path)
        if not p.exists():
            log.warning(
                f"Resume not found at '{path}'. "
                "Place your PDF resume at that path for better matching. "
                "Using default SDET skill list for now."
            )
            self.skills = DEFAULT_SDET_SKILLS
            return

        ext = p.suffix.lower()
        log.info(f"Loading resume from: {p} ({ext})")

        if ext == ".pdf":
            self.resume_text = self._read_pdf(p)
        else:
            self.resume_text = p.read_text(encoding="utf-8", errors="ignore")

        if not self.resume_text.strip():
            log.warning("Resume text extraction returned empty. Using default skills.")
            self.skills = DEFAULT_SDET_SKILLS
            return

        log.info(f"Resume loaded ({len(self.resume_text)} chars). Extracting skills via AI...")
        self._extract_with_ai()

    # ─── PDF Reading ──────────────────────────────────────────────────────────

    def _read_pdf(self, path: Path) -> str:
        """
        Try pdfplumber first (best for modern resumes), fall back to pypdf.
        For scanned/image PDFs, install pytesseract for OCR support.
        """
        # Strategy 1: pdfplumber — best for layout-aware extraction
        try:
            import pdfplumber
            text_parts = []
            with pdfplumber.open(path) as pdf:
                log.info(f"PDF has {len(pdf.pages)} page(s).")
                for page in pdf.pages:
                    page_text = page.extract_text()
                    if page_text:
                        text_parts.append(page_text)
                    # Also extract tables (skills sections in resumes are often tables)
                    for table in page.extract_tables():
                        for row in table:
                            if row:
                                text_parts.append(
                                    " | ".join(str(c) for c in row if c)
                                )
            result = "\n".join(text_parts)
            if result.strip():
                log.info("PDF read successfully via pdfplumber.")
                return result
        except ImportError:
            log.warning("pdfplumber not installed. Trying pypdf...")
        except Exception as e:
            log.warning(f"pdfplumber failed: {e}. Trying pypdf...")

        # Strategy 2: pypdf fallback
        try:
            from pypdf import PdfReader
            reader = PdfReader(str(path))
            text_parts = [
                page.extract_text()
                for page in reader.pages
                if page.extract_text()
            ]
            result = "\n".join(text_parts)
            if result.strip():
                log.info("PDF read successfully via pypdf.")
                return result
        except ImportError:
            log.warning("pypdf not installed either. Run: pip install pdfplumber pypdf")
        except Exception as e:
            log.warning(f"pypdf failed: {e}")

        log.error(
            "Could not read PDF.\n"
            "Fix: pip install pdfplumber\n"
            "If your resume is a scanned image, also install pytesseract for OCR."
        )
        return ""

    # ─── AI Skill Extraction ──────────────────────────────────────────────────

    def _extract_with_ai(self):
        """
        Send resume text to Claude to intelligently extract skills, experience,
        and seniority level. Falls back to regex if API call fails.
        """
        try:
            prompt = f"""You are a resume parser for SDET/QA roles. Analyze this resume and extract information as JSON.

Return ONLY valid JSON with this exact structure (no markdown fences, no explanation):
{{
  "skills": ["skill1", "skill2"],
  "experience_years": <integer>,
  "domains": ["domain1"],
  "summary": "2-3 sentence professional summary",
  "sdet_keywords": ["keyword1"]
}}

Rules:
- skills: ALL technical skills (tools, languages, frameworks, platforms, cloud, databases)
- experience_years: total years of professional work experience as an integer
- domains: industry domains e.g. "security", "fintech", "cloud", "mobile", "enterprise saas"
- sdet_keywords: SDET/QA-specific terms found in the resume
- All string values must be lowercase
- Be thorough — extract every technology mentioned

RESUME TEXT:
{self.resume_text[:4000]}
"""
            response = requests.post(
                "https://api.anthropic.com/v1/messages",
                headers={"Content-Type": "application/json"},
                json={
                    "model": "claude-sonnet-4-20250514",
                    "max_tokens": 1000,
                    "messages": [{"role": "user", "content": prompt}]
                },
                timeout=30
            )
            response.raise_for_status()
            data = response.json()
            raw = data["content"][0]["text"].strip()

            # Strip markdown fences if present
            raw = re.sub(r"^```json\s*", "", raw)
            raw = re.sub(r"^```\s*", "", raw)
            raw = re.sub(r"```$", "", raw).strip()

            parsed = json.loads(raw)

            # Merge skills + sdet_keywords, deduplicate
            all_skills = parsed.get("skills", []) + parsed.get("sdet_keywords", [])
            self.skills = list({s.lower().strip() for s in all_skills if s})
            self.experience_years = int(parsed.get("experience_years", 0))
            self.summary = parsed.get("summary", "")

            log.info(
                f"✅ AI resume parsing done: {len(self.skills)} skills extracted, "
                f"{self.experience_years} year(s) experience."
            )
            log.info(f"Top skills: {', '.join(self.skills[:15])}"
                     f"{'...' if len(self.skills) > 15 else ''}")

        except Exception as e:
            log.warning(f"AI extraction failed ({e}). Falling back to regex.")
            self._extract_with_regex()

    def _extract_with_regex(self):
        """Regex fallback: check which known skills appear in the resume text."""
        text = self.resume_text.lower()
        self.skills = [s for s in DEFAULT_SDET_SKILLS if s in text]
        if not self.skills:
            self.skills = DEFAULT_SDET_SKILLS

        # Rough experience year extraction from phrases like "5+ years"
        matches = re.findall(r"(\d+)\+?\s+years?", text)
        if matches:
            self.experience_years = max(int(m) for m in matches)

        log.info(f"Regex extraction: {len(self.skills)} skills found.")

    # ─── Scoring ─────────────────────────────────────────────────────────────

    def score(self, job_title: str, job_description: str = "") -> int:
        """
        Score a job 0–100 based on:
          - Title keyword match     → up to 40 pts
          - Skill overlap in desc   → up to 40 pts
          - Seniority alignment     → up to 20 pts
        """
        if not job_title:
            return 0

        title_lower = job_title.lower()
        desc_lower = job_description.lower() if job_description else ""

        # 1. Title match (40 pts)
        sdet_title_terms = [
            "sdet", "software development engineer in test",
            "software engineer in test", "test automation",
            "automation engineer", "qa automation", "quality engineer",
            "engineer in test", "platform engineer test", "test engineer"
        ]
        title_score = 40 if any(t in title_lower for t in sdet_title_terms) else 0

        # 2. Skill overlap (40 pts)
        if desc_lower and self.skills:
            hits = sum(1 for skill in self.skills if skill in desc_lower)
            skill_score = min(int((hits / len(self.skills)) * 200), 40)
        else:
            hits = sum(1 for skill in self.skills if skill in title_lower)
            skill_score = min(hits * 5, 40)

        # 3. Seniority alignment (20 pts)
        senior_words = ["senior", "sr.", "sr ", "lead", "principal", "staff"]
        junior_words = ["junior", "jr.", "jr ", "associate", "entry"]

        if self.experience_years >= 5:
            if any(w in title_lower for w in senior_words):
                seniority_score = 20
            elif any(w in title_lower for w in junior_words):
                seniority_score = 5
            else:
                seniority_score = 15
        elif self.experience_years >= 2:
            if any(w in title_lower for w in junior_words):
                seniority_score = 20
            elif any(w in title_lower for w in senior_words):
                seniority_score = 8
            else:
                seniority_score = 15
        else:
            seniority_score = 10

        return min(title_score + skill_score + seniority_score, 100)
