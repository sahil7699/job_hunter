# 🔍 SDET Job Hunter

Finds SDET openings at top security/tech companies daily and delivers them
to you via **Telegram** and/or **WhatsApp**.

No hardcoded ATS URLs. Uses **Google Jobs (SerpAPI)** + **JSearch (LinkedIn/Indeed/Glassdoor)**
so it works regardless of which hiring platform a company uses.

---

## How It Works

```
Your PDF Resume
      ↓
  Claude AI extracts your skills & experience
      ↓
  SerpAPI (Google Jobs) + JSearch (LinkedIn/Indeed)
  query each target company for SDET roles
      ↓
  Jobs scored against your resume (0–100%)
      ↓
  New jobs sent to Telegram / WhatsApp
  (already-seen jobs are skipped forever)
```

---

## Target Companies
Zscaler · Netskope · Palo Alto Networks · Akamai · Okta · CrowdStrike ·
SentinelOne · Cloudflare · Fortinet · Tenable · Cisco · Qualys · Rubrik · Wiz · Lacework

Add or remove any company in `job_hunter.py → TARGET_COMPANIES`. No other changes needed.

---

## Quick Start

### 1. Install
```bash
git clone https://github.com/sahil7699/job_hunter.git
cd job_hunter
python -m venv venv && source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Add your resume
```bash
cp ~/Downloads/your_resume.pdf resume.pdf
```

### 3. Get API keys (both are free)

**SerpAPI — Google Jobs (100 free searches/day)**
1. Sign up at https://serpapi.com
2. Go to Dashboard → copy your API key

**JSearch — LinkedIn + Indeed + Glassdoor (200 free requests/month)**
1. Sign up at https://rapidapi.com
2. Subscribe (free): https://rapidapi.com/letscrape-6bRBa3QguO5/api/jsearch
3. Copy your RapidAPI key from https://rapidapi.com/developer/dashboard

> You can start with just one key — the script uses whichever is configured.

### 4. Set up Telegram (free, recommended)
1. Message **@BotFather** on Telegram → `/newbot` → copy the token
2. Message **@userinfobot** → copy your chat ID

### 5. Set up WhatsApp (free via CallMeBot)
1. Save `+34 644 60 97 99` as "CallMeBot" in your contacts
2. Send `I allow callmebot to send me messages` to that number on WhatsApp
3. You'll receive your API key within seconds

### 6. Configure .env
```bash
cp .env.example .env
# Edit .env and fill in your keys
```

### 7. Run it
```bash
python job_hunter.py
```

---

## Schedule Daily Runs

### Linux / macOS — cron
```bash
crontab -e
# Run every day at 9:00 AM:
0 9 * * * /path/to/venv/bin/python /path/to/job_hunter/job_hunter.py
```

### Windows — Task Scheduler
1. Task Scheduler → Create Basic Task → Daily at 9:00 AM
2. Action: `C:\path\to\venv\Scripts\python.exe`
3. Arguments: `C:\path\to\job_hunter\job_hunter.py`

### Python scheduler (no cron needed)
```bash
python run_scheduler.py   # runs 24/7, fires daily at 09:00
```

### GitHub Actions (runs in cloud — laptop can be off) ✅ Best
Create `.github/workflows/job_hunter.yml`:
```yaml
name: SDET Job Hunter
on:
  schedule:
    - cron: '30 3 * * *'    # 9:00 AM IST = 3:30 AM UTC
  workflow_dispatch:         # also allows manual trigger

jobs:
  hunt:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: '3.11' }
      - run: pip install -r requirements.txt
      - run: python job_hunter.py
        env:
          RESUME_PATH: resume.pdf
          SERPAPI_KEY: ${{ secrets.SERPAPI_KEY }}
          JSEARCH_KEY: ${{ secrets.JSEARCH_KEY }}
          TELEGRAM_BOT_TOKEN: ${{ secrets.TELEGRAM_BOT_TOKEN }}
          TELEGRAM_CHAT_ID: ${{ secrets.TELEGRAM_CHAT_ID }}
          CALLMEBOT_PHONE: ${{ secrets.CALLMEBOT_PHONE }}
          CALLMEBOT_API_KEY: ${{ secrets.CALLMEBOT_API_KEY }}
```
Add secrets: GitHub repo → Settings → Secrets and variables → Actions → New secret

> **For GitHub Actions**: commit your `resume.pdf` to the repo (it's private), or store it as a base64 secret.

---

## Sample Telegram Message

```
🔍 SDET Job Alerts — 4 new openings found!

1. Zscaler
📌 Senior SDET — Cloud Platform
📍 San Jose, CA
📅 Posted: 3 days ago
🎯 Match: 🟩🟩🟩🟩🟩🟩🟩🟩⬜⬜ 80%
🔗 https://jobs.zscaler.com/...
📡 via Google Jobs

2. Okta
📌 Software Engineer in Test
📍 Bengaluru, India
📅 Posted: 1 day ago
🎯 Match: 🟩🟩🟩🟩🟩🟩🟩⬜⬜⬜ 70%
🔗 https://www.linkedin.com/jobs/...
📡 via LinkedIn
```

---

## Customization

| What to change | Where |
|---|---|
| Add / remove companies | `job_hunter.py` → `TARGET_COMPANIES` |
| Add search terms | `job_hunter.py` → `SEARCH_TERMS` |
| Change alert time | `run_scheduler.py` → `RUN_AT` |
| Reset seen jobs (resend all) | Delete `seen_jobs.json` |
| Resume path | `.env` → `RESUME_PATH` |
