#!/usr/bin/env python3
"""
ERJ Remote Job Board — the engine behind /jobs/.

Every listing on the board is written in the ERJ channel template, and only
roles open to someone living in Nigeria are published. Expired, closed and
not-eligible roles never feature.

Commands (run from the repo root):

  python3 jobboard.py daily              # what the GitHub Action runs at about 6am and 8pm WAT:
                                         # inbox -> fetch -> check -> build
  python3 jobboard.py import FILE.xlsx   # add rows from one sheet (--all = ignore the date window)
  python3 jobboard.py inbox              # import every sheet dropped in jobs/inbox/
  python3 jobboard.py fetch              # pull the public job feeds in jobs/data/config.json
  python3 jobboard.py direct             # swap job-board links for the employer's own link
  python3 jobboard.py check              # re-check every live link; close what has closed
  python3 jobboard.py build              # expire old rows and re-render jobs/index.html
  python3 jobboard.py build --check      # CI: fail if jobs/index.html is out of date
  python3 jobboard.py remove ID|URL      # take one listing down by hand
  python3 jobboard.py confirm            # read the page of every role not yet confirmed; apply the seven rules
  python3 jobboard.py selftest           # check the seven rules on known wordings
  python3 jobboard.py micro1-import P1.json [P2.json ...]
                                         # add today's micro1 roles from saved pages of
                                         # micro1's referral job list (used by the scheduled
                                         # task, because micro1 refuses GitHub's servers)

Data lives in jobs/data/:
  config.json    settings: date window, age limits, blocked sites, feeds, ATS boards
  listings.json  every live listing (this is what the page is built from)
  archive.json   closed / expired listings, kept so feeds never re-add them

Sheets: drop an .xlsx or .csv into jobs/inbox/ (GitHub: Add file > Upload files).
Every row then goes through the seven rules (cmd_confirm). The run that starts on upload reads every row (the ERJ sheets already
carry new roles only; set sheet_window_days in config.json to a number to accept
only rows dated within that many days) and moves the file to jobs/inbox/done/. The three ERJ sheet layouts in use (Master, All-Fields,
monthly October-style) are recognised by their headers, as is the simple
board template jobs/ERJ_Job_Board_Upload_Template.xlsx.

Requires Python 3.9+. openpyxl only for .xlsx (pip install openpyxl).
"""
from __future__ import annotations

import csv
import datetime as dt
import hashlib
import html
import json
import os
import re
import shutil
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.abspath(__file__))
JOBS = os.path.join(ROOT, "jobs")
DATA = os.path.join(JOBS, "data")
INBOX = os.path.join(JOBS, "inbox")
PAGE = os.path.join(JOBS, "index.html")
F_CONFIG = os.path.join(DATA, "config.json")
F_LIVE = os.path.join(DATA, "listings.json")
F_ARCHIVE = os.path.join(DATA, "archive.json")
F_HEALTH = os.path.join(os.path.dirname(F_ARCHIVE), "source_health.json")

WAT = dt.timezone(dt.timedelta(hours=1))
UA = "Mozilla/5.0 (compatible; ERJ-JobBoard/1.0; +https://everythingremotejob.com/jobs/)"

FAMILIES = [
    "Virtual Assistant & Admin",
    "Executive & Personal Assistant",
    "Customer Service & Success",
    "Community Management",
    "Executive & Operations",
    "Legal",
    "Sales & Accounts",
    "Marketing & Creative",
    "Finance & Accounting",
    "Data & Product",
    "Tutoring & Teaching",
    "Tech & IT",
    "Volunteer & Internship",
]

# Sheet tab names -> board family.
TAB_FAMILY = {
    "virtual assistant": "Virtual Assistant & Admin",
    "va & admin": "Virtual Assistant & Admin",
    "virtual assistant & admin": "Virtual Assistant & Admin",
    "executive assistant": "Executive & Personal Assistant",
    "personal assistant": "Executive & Personal Assistant",
    "executive & personal assistant": "Executive & Personal Assistant",
    "customer support": "Customer Service & Success",
    "customer service & success": "Customer Service & Success",
    "community management": "Community Management",
    "executive & operations": "Executive & Operations",
    "legal": "Legal",
    "sales & accounts": "Sales & Accounts",
    "marketing & creative": "Marketing & Creative",
    "finance & accounting": "Finance & Accounting",
    "data & product": "Data & Product",
    "tutoring & teaching": "Tutoring & Teaching",
    "tech & travel": "Tech & IT",
    "tech & it": "Tech & IT",
    "volunteer & internship": "Volunteer & Internship",
}

# Title keywords -> family, for feed listings. First match wins, so the more
# specific families come first.
FAMILY_RULES = [
    ("Volunteer & Internship", r"\b(intern|internship|volunteer|graduate trainee|apprentice)\b"),
    ("Executive & Personal Assistant", r"\b(executive assistant|personal assistant|chief of staff|\bEA\b)"),
    ("Virtual Assistant & Admin", r"\b(virtual assistant|admin(istrative)?|data entry|office (manager|assistant)|receptionist|\bVA\b)"),
    ("Community Management", r"\b(community|moderator|moderation|discord)\b"),
    ("Customer Service & Success", r"\b(customer|client success|support (specialist|agent|representative|associate)|help ?desk|call cent(er|re)|cx\b|technical support|account manager)"),
    ("Legal", r"\b(legal|lawyer|attorney|paralegal|counsel|compliance|contract manager)\b"),
    ("Tutoring & Teaching", r"\b(tutor|teacher|teaching|instructor|lecturer|curriculum|educator)\b"),
    ("Finance & Accounting", r"\b(account(ant|ing)|bookkeep|finance|financial|payroll|audit|tax|controller|treasury|accounts (payable|receivable))"),
    ("Sales & Accounts", r"\b(sales|business development|\bsdr\b|\bbdr\b|account executive|lead gen|appointment sett|closer|partnerships?)\b"),
    ("Marketing & Creative", r"\b(market|seo|content|copywrit|writer|editor|social media|brand|design(er)?|graphic|video|motion|ui|ux|creative|growth|media buyer|pr\b|communications)"),
    ("Data & Product", r"\b(data|analyst|analytics|product (manager|owner|analyst)|\bbi\b|insights|research(er)?|scientist|machine learning|\bml\b|\bai\b trainer)"),
    ("Executive & Operations", r"\b(operations|ops\b|project (manager|coordinator)|program(me)? manager|coordinator|procurement|supply chain|logistics|hr\b|human resources|recruit|talent|people)"),
    ("Tech & IT", r"\b(engineer|developer|devops|sre\b|software|frontend|front-end|backend|back-end|full ?stack|qa\b|test(er|ing)|security|cloud|it\b|sysadmin|network|mobile|android|ios|web)"),
]

# The one format for a shared job (owner's choice, 30 Dec 2026, after the share test):
# the ERJ job page on line two, the company link near the end. The share button puts
# the tagged job-page link where %URL% stands.
TEMPLATE = (
    "👨🏽‍💻 *{title}* at {company}\n"
    "👉🏽 Free CV check for this role + similar jobs: %URL%\n\n"
    "🌍 Remote Region: {region}\n"
    "🇳🇬 Nigeria Eligible: YES\n"
    "⏰ Job Type: {jtype}\n"
    "💼 Experience: {experience}\n"
    "💰 Salary: {salary}\n\n"
    "📌 WHAT THEY'RE LOOKING FOR\n"
    "{bullets}\n\n"
    "*WHY IT MADE THE BOARD*\n"
    "{why}\n\n"
    "🔗 APPLY ON THE COMPANY'S SITE:\n"
    "{apply}\n\n"
    "🔔 More remote jobs like this every day: follow Everything Remote Job on WhatsApp\n"
    "{channel}\n\n"
    "Everything Remote Job · Work Beyond Borders."
)
CHANNEL_URL = "https://whatsapp.com/channel/0029Vaym4DE3mFY2wCrC713S"


# ─────────────────────────────────────────────────────────────── utilities

def today():
    forced = os.environ.get("ERJ_TODAY")  # for tests: YYYY-MM-DD
    if forced:
        return dt.date.fromisoformat(forced)
    return dt.datetime.now(WAT).date()


def load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default


def save(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1, sort_keys=False)
        f.write("\n")
    os.replace(tmp, path)


def clean(s):
    if s is None:
        return ""
    s = str(s).replace(" ", " ")
    s = re.sub(r"[ \t]+", " ", s)
    return s.strip(" \t\n;,")


def dash(s):
    """Sheets use '—' for 'nothing here'."""
    s = clean(s)
    return "" if s in ("—", "-", "–", "n/a", "N/A", "None", "none") else s


TRACKING = re.compile(r"^(utm_|ref$|refs$|source$|src$|gh_src$|lever-source|trk$|trackingid$)", re.I)


def norm_url(u):
    u = clean(u)
    if not u:
        return ""
    if u.startswith("www."):
        u = "https://" + u
    try:
        p = urllib.parse.urlsplit(u)
    except ValueError:
        return u
    q = [(k, v) for k, v in urllib.parse.parse_qsl(p.query, keep_blank_values=True) if not TRACKING.match(k)]
    path = p.path.rstrip("/") or "/"
    return urllib.parse.urlunsplit((p.scheme.lower() or "https", p.netloc.lower(), path, urllib.parse.urlencode(q), ""))


# Links that open one referral page for every role (micro1 referral list, Mercor
# referral link). Several roles share the link, so the title is part of their id.
SHARED_REFERRAL = re.compile(r"refer\.micro1\.ai/referral|t\.mercor\.com/|work\.mercor\.com/?(\?|$)", re.I)


def make_id(apply, title, company):
    key = norm_url(apply) or (clean(title).lower() + "|" + clean(company).lower())
    if key and SHARED_REFERRAL.search(key):
        key += "|" + clean(title).lower()
    return hashlib.sha1(key.lower().encode()).hexdigest()[:10]


def dupe_key(title, company):
    t = re.sub(r"[^a-z0-9]+", " ", clean(title).lower()).strip()
    c = re.sub(r"[^a-z0-9]+", " ", clean(company).lower()).strip()
    c = re.sub(r"\b(ltd|limited|inc|llc|plc|careers|group)\b", "", c).strip()
    return t + "|" + c


def domain(u):
    try:
        return urllib.parse.urlsplit(u).netloc.lower().removeprefix("www.")
    except Exception:
        return ""


def search_page(u):
    """A board's search-results page is not a job: nothing to apply to."""
    d, low = domain(u), u.lower()
    if "indeed." in d:
        return not re.search(r"[?&](v?jk)=|viewjob", low)
    if "glassdoor." in d:
        return "srch_" in low or "/job/" in low and "-jobs-" in low
    if "linkedin." in d:
        return "/jobs/view/" not in low
    return bool(re.search(r"jooble\.|/search\?|[?&](q|keywords?)=", low))


def blocked(u, cfg):
    d = domain(u)
    return any(d == b or d.endswith("." + b) for b in cfg["blocked_domains"])


MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


def parse_date(s, ref=None):
    """'25 Sep 2026', '~23 Sep 2026', '1 Oct 2026, 21:02 WAT', 'Sep 21', 'apply by 20 Nov',
    '2026-10-01', datetime objects. Ranges take the first day. Returns a date or None."""
    if s is None or s == "":
        return None
    if isinstance(s, dt.datetime):
        return s.date()
    if isinstance(s, dt.date):
        return s
    if isinstance(s, (int, float)):
        if s > 10**11:  # epoch ms
            return dt.datetime.fromtimestamp(s / 1000, WAT).date()
        if s > 10**8:
            return dt.datetime.fromtimestamp(s, WAT).date()
        return None
    t = str(s).strip()
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", t)
    if m:
        try:
            return dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            return None
    ref = ref or today()
    m = re.search(r"(\d{1,2})(?:\s*[–-]\s*\d{1,2})?\s+([A-Za-z]{3,9})\.?,?\s*(\d{4})?", t)
    if m and m.group(2)[:3].lower() in MONTHS:
        d, mon, y = int(m.group(1)), MONTHS[m.group(2)[:3].lower()], m.group(3)
    else:
        m = re.search(r"([A-Za-z]{3,9})\.?\s+(\d{1,2})(?!\d)(?:st|nd|rd|th)?,?\s*(\d{4})?", t)
        if not (m and m.group(1)[:3].lower() in MONTHS):
            return None
        mon, d, y = MONTHS[m.group(1)[:3].lower()], int(m.group(2)), m.group(3)
    year = int(y) if y else ref.year
    try:
        out = dt.date(year, mon, d)
    except ValueError:
        return None
    if not y and (out - ref).days > 200:  # 'Dec 30' read in January
        out = out.replace(year=year - 1)
    return out


def fmt_date(d):
    return f"{d.day} {d.strftime('%b')} {d.year}" if d else ""


def html_text(h):
    if not h:
        return ""
    h = html.unescape(str(h))
    h = re.sub(r"(?is)<(script|style).*?</\1>", " ", h)
    h = re.sub(r"(?i)<br\s*/?>|</p>|</li>|</h\d>|</div>", "\n", h)
    h = re.sub(r"<[^>]+>", " ", h)
    h = html.unescape(h)
    h = re.sub(r"[ \t ]+", " ", h)
    return re.sub(r"\n\s*\n+", "\n", h).strip()


# ──────────────────────────────────────────────── field writers (template)

def job_type(*texts):
    t = " ".join(clean(x).lower() for x in texts if x)
    if re.search(r"intern", t):
        return "Internship"
    if re.search(r"part[\s_-]?time", t):
        return "Part-Time"
    if re.search(r"contract|freelance|consult|independent|temporary|fixed[\s-]?term", t):
        return "Contract"
    if re.search(r"full[\s_-]?time|fulltime|permanent", t):
        return "Full-Time"
    return ""


def experience_from(text, level=""):
    t = html_text(text)
    m = re.search(r"(\d{1,2})\s*(?:\+|plus)?\s*(?:[–\-to]+\s*(\d{1,2})\s*\+?)?\s*(?:years?|yrs?)\b", t, re.I)
    if m:
        a, b = int(m.group(1)), m.group(2)
        if a <= 20:
            return f"{a}–{b} years" if b and int(b) > a else f"{a}+ year{'s' if a != 1 else ''}"
    lv = clean(level).lower()
    for k, v in (("intern", "Internship / no experience required"), ("entry", "Entry level"), ("junior", "Junior"),
                 ("mid", "Mid-level"), ("senior", "Senior"), ("lead", "Lead"), ("manager", "Manager level"),
                 ("director", "Director level"), ("executive", "Executive level")):
        if k in lv:
            return v
    return ""


MONEY = re.compile(
    r"((?:US)?\$|USD\s?|₦|NGN\s?|N(?=\d{2,3},\d{3})|£|€|GBP\s?|EUR\s?)\s?\d[\d,\.]*\s?[kK]?"
    r"(?:\s?(?:[–\-]|to)\s?(?:(?:US)?\$|₦|£|€)?\s?\d[\d,\.]*\s?[kK]?)?"
    r"(?:\s?(?:/|per|a)\s?(?:hour|hr|h|month|mo|year|yr|annum|week|wk|day))?",
    re.I)


def salary_from(*texts):
    for t in texts:
        if not t:
            continue
        m = MONEY.search(html_text(t))
        if m:
            s = m.group(0).strip()
            if re.search(r"\d", s) and not re.fullmatch(r"\$?\d{1,2}", s):
                return s
    return ""


def fmt_money(lo, hi, cur, period):
    if not lo and not hi:
        return ""
    sym = {"USD": "$", "GBP": "£", "EUR": "€", "NGN": "₦"}.get((cur or "USD").upper(), (cur or "") + " ")
    def n(x):
        x = float(x)
        return f"{sym}{x:,.0f}" if x >= 100 else f"{sym}{x:,.2f}".rstrip("0").rstrip(".")
    per = {"yearly": "year", "year": "year", "annual": "year", "monthly": "month", "month": "month",
           "hourly": "hour", "hour": "hour", "weekly": "week", "daily": "day"}.get(clean(period).lower(), "")
    body = f"{n(lo)} – {n(hi)}" if lo and hi and float(hi) > float(lo) else n(lo or hi)
    return body + (f" / {per}" if per else "")


SPLIT = re.compile(r";\s*|\n+|,\s+(?![^()]*\))")


def bullets_from_text(text, limit=4):
    """Short sheet text like 'SQL, Python, Airflow; core hours 10am–3pm' -> list."""
    out = []
    for part in SPLIT.split(clean(text)):
        p = clean(part)
        if not p or MONEY.fullmatch(p) or len(p) < 3:
            continue
        if re.fullmatch(r"[$₦£€]?[\d,\.–\- k/]+(month|hour|hr|year|yr)?", p, re.I):
            continue
        out.append(p[0].upper() + p[1:])
    # Short comma lists (tools) read better merged two-by-two.
    if len(out) > limit and all(len(x) < 28 for x in out):
        merged, i = [], 0
        per = -(-len(out) // limit)
        while i < len(out):
            merged.append(", ".join(out[i:i + per]))
            i += per
        out = merged
    return out[:limit]


SECTION_HINT = re.compile(
    r"(requirement|qualification|what you('|’)?ll (need|bring)|what we('|’)?re looking for|"
    r"about you|you (have|bring|are)|skills|must have|who you are|ideal candidate|experience)", re.I)


REQ_WORDS = re.compile(r"\b(experience|proficien|skill|abilit|knowledge|familiar|degree|strong|excellent|"
                       r"must|you have|understanding|comfortable|fluent|track record|background)", re.I)
PERK_WORDS = re.compile(r"\b(salary|compensation|bonus|stipend|benefit|equity|pto|vacation|leave|insurance|"
                        r"401k|pension|health|we offer|perks?)\b", re.I)


def tidy_item(it):
    it = clean(re.sub(r"\s+", " ", it)).rstrip(".")
    # 'Bold lead. Long explanation…' -> keep the bold lead.
    m = re.match(r"(.{12,110}?)[.:]\s+[A-Z]", it)
    if m and len(it) > 110:
        it = m.group(1)
    if len(it) > 140:
        cut = max(it.rfind("; ", 0, 140), it.rfind(", ", 0, 140), it.rfind(" (", 0, 140), it.rfind(" and ", 0, 140))
        it = it[:cut].rstrip(" ,;(") if cut > 60 else it[:137].rsplit(" ", 1)[0] + "…"
    return it[:1].upper() + it[1:]


def bullets_from_html(desc, limit=4):
    """Pick up to four requirement lines from a job description: the list under a
    requirements heading if there is one, else the list that reads most like
    requirements. Pay and perks lines are never used."""
    if not desc:
        return []
    h = html.unescape(str(desc))
    lists = []
    for m in re.finditer(r"(?is)<ul[^>]*>(.*?)</ul>", h):
        items = [html_text(x) for x in re.findall(r"(?is)<li[^>]*>(.*?)</li>", m.group(1))]
        items = [x for x in items if 8 <= len(x) <= 400 and not PERK_WORDS.search(x)]
        if not items:
            continue
        before = html_text(h[max(0, m.start() - 400):m.start()])[-160:]
        score = 5 * bool(SECTION_HINT.search(before)) + sum(bool(REQ_WORDS.search(x)) for x in items)
        score -= 4 * bool(re.search(r"(benefit|perk|what we offer|you('|’)?ll get|why (join|work)|responsibilit|you will do|day to day)", before, re.I))
        lists.append((score, items))
    if lists:
        items = max(lists, key=lambda t: t[0])[1]
    else:
        sents = re.split(r"(?<=[.!?])\s+", html_text(h))
        items = [x for x in sents if REQ_WORDS.search(x) and not PERK_WORDS.search(x)]
    out = []
    for it in items:
        it = tidy_item(it)
        if len(it) < 8 or it.lower() in (o.lower() for o in out) or re.fullmatch(
                r"(eligibility |minimum |key )?(requirements?|qualifications?|skills|responsibilities)", it, re.I):
            continue
        out.append(it)
        if len(out) == limit:
            break
    return out


def why_line(j):
    """'WHY IT MADE THE BOARD' — written from the listing's own facts, never invented."""
    region = j["region"].lower()
    parts = []
    if "nigeria" in region or "lagos" in region or "abuja" in region:
        parts.append("Open to candidates in Nigeria by name")
    elif "africa" in region:
        parts.append("Open across Africa, Nigeria included")
    elif re.search(r"worldwide|anywhere|global|all countries|any country", region):
        parts.append("The job page opens this role worldwide, so you can apply from Nigeria")
    else:
        parts.append("Open to remote applicants in Nigeria")
    sal = j["salary"]
    if sal and sal != "Undisclosed" and MONEY.search(sal):
        if re.search(r"\$|usd|£|€", sal, re.I):
            parts.append(f"pays in foreign currency ({sal})")
        else:
            parts.append(f"pay is stated upfront ({sal})")
    first = parts[0] + (", and " + parts[1] if len(parts) > 1 else "") + "."
    extra = []
    exp = j["experience"].lower()
    if re.search(r"intern|entry|no experience|junior|\b0[–\-+]|\b1\+ year\b", exp):
        extra.append("A realistic entry point if you are early in your remote career")
    if j["type"] == "Part-Time":
        extra.append("Part-time, so it can sit beside a current job")
    elif j["type"] == "Contract":
        extra.append("Contract work: a fast way to earn a first remote reference")
    if j.get("direct"):
        extra.append("You apply directly on the employer's own page")
    return first + (" " + extra[0] + "." if extra else "")


PHONE = re.compile(r"(?:\+?234|\b0)[\s-]?[789][01]\d(?:[\s-]?\d){7}\b")


def scrub(s):
    """Phone numbers in employer text never reach the page: the site carries one line only."""
    return PHONE.sub("[number on the employer's page]", s) if isinstance(s, str) else s


def finalise(j, cfg):
    """Fill defaults, write the WHY line and the copy text."""
    for k in ("title", "company", "region", "experience", "salary", "why"):
        j[k] = scrub(j.get(k))
    j["bullets"] = [scrub(b) for b in (j.get("bullets") or [])]
    j["title"] = clean(j["title"])
    j["company"] = clean(j["company"]) or "Not stated"
    j["region"] = clean(j["region"]) or "Remote"
    j["type"] = j.get("type") or "Not stated"
    j["experience"] = clean(j.get("experience")) or "Not stated"
    sal = clean(j.get("salary"))
    if not sal or re.match(r"(not stated|not disclosed|undisclosed|competitive|n/?a|tbd|negotiable)\b", sal, re.I):
        sal = "Undisclosed"
    j["salary"] = sal
    def pay_only(b):
        m = MONEY.search(b)
        return bool(m) and len(m.group(0)) >= 0.45 * len(b)
    j["bullets"] = [b for b in (j.get("bullets") or []) if b and not pay_only(b)][:4] or ["Full requirements are on the employer's page"]
    j["apply"] = with_referral(j["apply"], cfg)
    with_code(j, cfg)
    d = domain(j["apply"])
    j["direct"] = bool(re.search(r"greenhouse|lever\.co|ashbyhq|breezy|workable|smartrecruiters|bamboohr|recruitee|rippling|polymer|zohorecruit|teamtailor|careers", d))
    if not j.get("why"):
        j["why"] = why_line(j)
    j["family"] = j.get("family") if j.get("family") in FAMILIES else classify(j["title"])
    return j


def copy_text(j):
    return TEMPLATE.format(
        title=j["title"], company=j["company"], region=j["region"], jtype=j["type"],
        experience=j["experience"], salary=j["salary"],
        bullets="\n".join("◽ " + b for b in j["bullets"]),
        why=j["why"], apply=j["apply"], channel=CHANNEL_URL)


def classify(title):
    for fam, rx in FAMILY_RULES:
        if re.search(rx, title, re.I):
            return fam
    return "Executive & Operations"


# ───────────────────────────────────────────────────── eligibility rules

OTHER_COUNTRIES = (r"kenya|ghana|zambia|uganda|jamaica|caribbean|south africa|\bsa\b|canada|\bus\b|usa|united states|"
                   r"\buk\b|united kingdom|europe|\beu\b|mauritius|namibia|cameroon|india|philippines|latam|"
                   r"brazil|mexico|australia|germany|france|spain|portugal|egypt|morocco|rwanda|tanzania|ethiopia|"
                   r"myanmar|burmese|vietnam|indonesia|thailand|japan|korea|china|turkey|poland|romania|ukraine|"
                   r"argentina|colombia|chile|peru|ireland|netherlands|italy|sweden|new zealand|singapore|malaysia|"
                   r"israel|uae|dubai|saudi|qatar|mauritius|seychelles|madagascar|mozambique|angola|sudan|somalia|tunisia|"
                   r"algeria|libya|benin|togo|mali\b|burkina|liberia|sierra leone|gambia|lesotho|eswatini|congo|drc\b|gabon|"
                   r"zimbabwe|botswana|malawi|senegal|ivory coast|côte|pakistan|bangladesh|apac|asia|"
                   r"casablanca|cairo|accra|kigali|johannesburg|cape town|nairobi|north america|americas")


def region_open_to_nigeria(region):
    """A region that names a country other than Nigeria must also say Nigeria,
    Africa-wide or worldwide. 'Mauritius remote' fails; 'Kenya, Nigeria, South Africa' passes."""
    r = clean(region).lower()
    if re.search(r"restriction (is )?(not )?stated|not stated|unconfirmed|per board|per listing", r):
        return False  # silence on country is not the employer opening the role to Nigeria
    if re.search(r"other african|one african|single african|an african country", r) and "nigeria" not in r:
        return False  # one unnamed African country is not Nigeria
    if not r or re.search(r"nigeria|lagos|abuja|worldwide|anywhere|global|all countries|any country", r):
        return True
    if re.search(r"\bafrica\b|african continent|anywhere in africa|across africa", r.replace("south africa", "")) and not re.search(r"other african", r):
        return True
    if re.search(OTHER_COUNTRIES, r):
        return False
    return not re.search(r"\b(only|based|residents?)\b", r)


def sheet_eligible(text):
    """The sheet's own 'Nigeria eligible?' column. Only clear yeses pass."""
    t = clean(text).lower()
    if not t:
        return False
    if re.search(r"appears|per listing|verif|not established|historically|potentially|was |needs|confirm|"
                 r"listed for|no evidence|^no\b|no for ng|nigeria no|if you can", t):
        return False
    if "nigeria" in t or "lagos" in t:
        return True
    if not t.startswith("yes"):
        return False
    if re.search(OTHER_COUNTRIES, t):
        return "worldwide" in t or "africa" in t and "south africa" not in t
    return True


POSITIVE = re.compile(
    r"\b(worldwide|anywhere|global(ly)?|international|all countries|any country|any location|"
    r"nigeria|lagos|abuja|africa|emea \(incl(uding)? africa\))\b", re.I)
NEGATIVE = re.compile(
    r"(\b(us|u\.s\.|usa|united states|uk|u\.k\.|united kingdom|canada|eu|europe|european|latam|philippines|india|"
    r"australia|germany|brazil|mexico)[- ]?(only|residents? only|citizens? only|based (candidates|applicants|residents|talent) only)\b"
    r"|(open|available) (only )?to (candidates|applicants|residents) (in|of|from) (the\s+)?(us|usa|united states|uk|canada|europe|eu|latam|philippines|india)\b"
    r"|(candidates|applicants) must (be|reside|live) (located |based )?in (the\s+)?(us|usa|united states|uk|canada|europe|eu|latam|philippines|india)\b"
    r"|must (be|reside|live|be located|be based)\s+(in|within)\s+(the\s+)?(us|u\.s\.|usa|united states|uk|united kingdom|canada|europe|eu|latam|india|philippines|australia|brazil|mexico)"
    r"|authori[sz]ed to work in (the\s+)?(us|u\.s\.|usa|united states|uk|united kingdom|canada|eu|europe)"
    r"|(us|u\.s\.) work authori[sz]ation|right to work in the uk|w-?2 (employee|only)|\bsecurity clearance\b"
    r"|(exclud|except)\w*[^.]{0,80}nigeria|not (able|eligible)[^.]{0,60}nigeria"
    r"|only (hire|accept|consider)[^.]{0,40}(in|from) (the\s+)?(us|usa|united states|uk|canada|europe|eu|latam))", re.I)


GLOBAL_PROOF = re.compile(
    r"\b(hire (globally|worldwide|anywhere|internationally)|work from anywhere|anywhere in the world|from any country|"
    r"open to (candidates|applicants|talent) (from |in )?(anywhere|any country|all countries|worldwide)|"
    r"fully distributed|location[- ]independent|globally distributed|nigeria|africa)\b", re.I)


EN_WORDS = {"the", "and", "to", "of", "with", "for", "in", "you", "your", "a", "is", "on", "or", "we", "will", "our",
            "are", "be", "as", "this", "an", "role", "work", "team", "experience"}


def not_english(*parts):
    """True when an advert is written in another language (the board is read in English).
    Two signals: mostly non-Latin letters (Cyrillic, Arabic, Chinese...), or Latin text with
    almost none of the commonest English words."""
    t = " ".join(html_text(p) if p and "<" in str(p) else str(p or "") for p in parts)
    letters = [c for c in t if c.isalpha()]
    if len(letters) < 40:
        return False
    latin = sum(1 for c in letters if c < "\u0250")
    if latin / len(letters) < 0.8:
        return True
    words = re.findall(r"[a-z']+", t.lower())
    return len(words) >= 30 and sum(w in EN_WORDS for w in words) / len(words) < 0.04


PHYSICAL_TITLE = re.compile(
    r"\bbranch (experience |operations |service )?(manager|officer|supervisor|lead)\b|resident internal control|"
    r"\bteller\b|\bcashier\b|\b(pos|repair|field) technician\b|\bfield (sales|verification|operations) (officer|lead|agent)\b|"
    r"\bstate inventory officer\b|\bregional security officer\b", re.I)


def office_role(location, title, desc=""):
    """Company boards in Nigeria post office and field roles beside remote ones
    (e.g. "Kano, Nigeria / Headquarters"). A role named to one place, with no
    remote wording in its location, title or description, is an office role."""
    loc = clean(location).lower()
    # Some boards label every Nigerian role "Remote, Nigeria", even branch and field
    # jobs that are plainly done in person. The title gives those away.
    if PHYSICAL_TITLE.search(clean(title)):
        return True
    if re.search(r"remote|anywhere|worldwide|global|telecommut|online|work from home", loc + " " + clean(title).lower()):
        return False
    if re.search(r"hybrid|on-?site|in-office|headquart|headquat|\boffice\b", loc):
        return True
    return not re.search(r"\bremote\b|work from home|work from anywhere|telecommut|distributed team", html_text(desc or "")[:20000], re.I)


def location_ok(location, desc="", strict=False):
    """Feed listings: the employer's own location text must open the role to Nigeria,
    and the description must not shut it. 'Remote' on its own never counts."""
    loc = clean(location).lower()
    # "(US preferred)" is a preference, not a restriction; "any country not under sanctions" is worldwide.
    loc = re.sub(r"\(?\b[\w ,./]+ preferred\)?", "", loc).strip(" ,;")
    body = html_text(desc)[:20000]
    if NEGATIVE.search(body) or NEGATIVE.search(loc):
        return False, "description restricts the country"
    if re.search(r"nigeria|lagos|abuja", loc):
        return True, ""
    if "south africa" in loc and not re.search(r"\bafrica\b(?!.*south)", loc.replace("south africa", "")):
        return False, "location is South Africa"
    if re.search(r"\bafrica\b|african continent|anywhere in africa|across africa", loc):
        return True, ""
    if re.search(r"worldwide|anywhere|global|international|all countries|any country|any location", loc):
        if re.search(OTHER_COUNTRIES, loc) and not re.search(r"worldwide|anywhere", loc):
            return False, "location names other countries"
        if strict and not GLOBAL_PROOF.search(body):
            return False, "board says worldwide but the employer's text never says so"
        return True, ""
    if "emea" in loc:
        # EMEA covers Nigeria on a map, not always on a payroll: it needs Nigeria or Africa named.
        if re.search(OTHER_COUNTRIES + r"|americas|london", loc.replace("emea", "")):
            return False, "location lists other regions alongside EMEA"
        if re.search(r"\b(nigeria|africa)\b", body, re.I) and not re.search(r"south africa", body, re.I):
            return True, ""
        return False, "location says EMEA without naming Nigeria or Africa"
    if loc in ("remote", "fully remote", "100% remote", "remote-first", ""):
        body = re.sub(r"(?i)south africa", "", body)
        if re.search(r"\b(nigeria|africa)\b", body, re.I) or re.search(
                r"\b(work from anywhere|anywhere in the world|worldwide|from any country|location[- ]independent)\b", body, re.I) or any(
                not NOT_HIRING.search(m.group(0)) for m in REACH.finditer(fold(body))):
            return True, ""  # the gate (rules_on_page) reads the same wording again on the employer's page
        return False, "location only says remote; no country rule stated"
    return False, f"location is {clean(location)[:60]}"


# ─────────────────────────────────────────────────────────── sheet import

HEAD = {
    "title": ("role", "job title", "title", "position"),
    "company": ("company", "employer", "organisation", "organization"),
    "region": ("remote geography", "remote region", "who can apply", "geography", "region"),
    "location": ("location",),
    "eligible": ("nigeria eligible", "eligible"),
    "experience": ("experience", "level"),
    "jtype": ("job type", "type"),
    "reqs": ("key requirements", "recurring requirements", "requirements", "looking for"),
    "salary": ("pay", "salary", "compensation"),
    "deadline": ("deadline", "closing date", "closes"),
    "posted": ("date posted", "posted"),
    "howto": ("how to apply",),
    "apply": ("apply link", "apply / source link", "apply here", "link", "url"),
    "found": ("found on", "source"),
    "status": ("status",),
    "checked": ("checked",),
    "notes": ("notes", "note", "why excluded if excluded", "why excluded", "why"),
    "why": ("why it made the board",),
    "family": ("job family", "field", "category"),
    "b1": ("looking for 1", "bullet 1"), "b2": ("looking for 2", "bullet 2"),
    "b3": ("looking for 3", "bullet 3"), "b4": ("looking for 4", "bullet 4"),
}
SKIP_TABS = re.compile(r"summary|request|excluded|archive|readme|how to|instructions|rules", re.I)


MICRO1_TAB = re.compile(r"micro1", re.I)
MICRO1_REGION = "Remote — worldwide (micro1 global expert network)"
MERCOR_TAB = re.compile(r"mercor", re.I)
MERCOR_REGION = "Remote — worldwide (Mercor expert network)"


def mercor_referral(apply, cfg):
    """Mercor roles keep their own job page with ERJ's referral code added
    (config feeds.mercor.referral_code), so the applicant lands on the role and
    the sign-up is credited to ERJ. Links with no job page use referral_link."""
    m = (cfg.get("feeds") or {}).get("mercor") or {}
    ref, code = clean(m.get("referral_link")), clean(m.get("referral_code"))
    a = clean(apply)
    if "mercor.com" not in domain(a) or "t.mercor.com" in domain(a) or re.search(r"[?&]ref(erral)?(code)?=", a, re.I):
        return a
    if code and urllib.parse.urlparse(a).path.strip("/"):
        return a + ("&" if "?" in a else "?") + "referralCode=" + urllib.parse.quote(code)
    return ref or a

# micro1 tab "Field" text -> board family (first match wins)
MICRO1_FIELD_FAMILY = [
    (r"financ|account|trad|quant|rates", "Finance & Accounting"), (r"\blaw|legal", "Legal"),
    (r"teach|tutor|educat|language", "Tutoring & Teaching"),
    (r"creative|design|film|sound|video prod|media|\bart\b|\bartist|music", "Marketing & Creative"),
    (r"engineer|software|develop|code|coding|tech|cyber|robot|game", "Tech & IT"),
    (r"data|ai\b|annotat|label|evaluat|research|science", "Data & Product"),
    (r"business|operation|admin", "Executive & Operations"),
]


def map_header(cells, need_company=True):
    labels = [clean(c).lower() for c in cells]
    if not ("role" in labels or "job title" in labels or "title" in labels):
        return None
    if need_company and not any("company" in l for l in labels):
        return None
    col = {}
    # Exact names first so 'why it made the board' is not taken by 'why'.
    for key, names in HEAD.items():
        for i, l in enumerate(labels):
            if i in col.values():
                continue
            if l in names:
                col[key] = i
                break
    for key, names in HEAD.items():
        if key in col:
            continue
        for i, l in enumerate(labels):
            if i in col.values() or not l:
                continue
            if any(l.startswith(n) for n in names):
                col[key] = i
                break
    return col


def read_rows(path):
    """Yield (tab_name, header_map, values, links) for every data row."""
    if path.lower().endswith(".csv"):
        with open(path, encoding="utf-8-sig", newline="") as f:
            rows = list(csv.reader(f))
        hm = None
        for r in rows:
            if hm is None:
                hm = map_header(r)
                continue
            yield os.path.splitext(os.path.basename(path))[0], hm, r, [None] * len(r)
        return
    import openpyxl  # noqa: needed only for xlsx
    wb = openpyxl.load_workbook(path, data_only=True)
    for ws in wb.worksheets:
        if SKIP_TABS.search(ws.title):
            continue
        hm = None
        for row in ws.iter_rows():
            vals = [c.value for c in row]
            if hm is None:
                # The micro1 Referral tab has no Company column: every row is micro1.
                # The micro1 and Mercor referral tabs have no Company column.
                hm = map_header(vals, need_company=not (MICRO1_TAB.search(ws.title) or MERCOR_TAB.search(ws.title)))
                continue
            links = [(c.hyperlink.target if c.hyperlink is not None else None) for c in row]
            yield ws.title, hm, vals, links


def row_to_listing(tab, hm, vals, links, cfg, source_name):
    g = lambda k: vals[hm[k]] if k in hm and hm[k] < len(vals) else None
    title = dash(g("title"))
    if not title or len(title) < 3 or title.lower().startswith(("no qualifying", "▸", "add ")):
        return None, None
    company = dash(g("company"))
    is_micro1 = bool(MICRO1_TAB.search(tab)) and not company
    is_mercor = bool(MERCOR_TAB.search(tab)) and not company
    if is_mercor:
        company = "Mercor"
    if is_micro1 or is_mercor:
        if is_micro1:
            company = "micro1"
        if FOREIGN_LANGUAGE.search(title):
            return None, "needs another language"
        if LICENSED.search(title):
            return None, "needs a licence or clearance from another country"
    if not company:
        return None, None
    reasons = []
    apply = ""
    if "apply" in hm:
        i = hm["apply"]
        apply = (links[i] if i < len(links) and links[i] else None) or dash(vals[i] if i < len(vals) else "")
    if not apply:
        for k, v in enumerate(vals):  # any hyperlink on the row
            if k < len(links) and links[k] and str(links[k]).startswith("http"):
                apply = links[k]
                break
    apply = clean(apply)
    if is_mercor and not apply:
        apply = clean(((cfg.get("feeds") or {}).get("mercor") or {}).get("referral_link"))
    apply = mercor_referral(apply, cfg)
    if not apply.startswith("http") and "@" not in apply:
        return None, "no apply link"
    status = dash(g("status")).lower()
    if status and not (status.startswith("live") or status.startswith("closing soon") or status.startswith("open")):
        return None, f"status: {dash(g('status'))}"
    loc = dash(g("location"))
    region = dash(g("region")) or loc or (MICRO1_REGION if is_micro1 else MERCOR_REGION if is_mercor else "")
    # micro1 and Mercor roles are global contractor roles: a sheet that writes only
    # "Remote (contractor)" names no country, so read it as their usual reach.
    m1 = is_micro1 or company.lower() == "micro1"
    if (m1 or is_mercor or company.lower() == "mercor") and not location_ok(region)[0] and region_open_to_nigeria(region):
        region = MICRO1_REGION if m1 else MERCOR_REGION
    if "eligible" in hm:
        if not sheet_eligible(g("eligible")):
            return None, f"eligibility not confirmed ({dash(g('eligible'))})"
    else:
        ok, why = location_ok(region)
        if not ok:
            return None, why
    if loc and "region" in hm and not re.match(r"\W*(nigeria|worldwide|africa\s*[—-]\s*multi|global|anywhere)", loc, re.I):
        return None, f"filed under {loc}"
    if not_english(title, dash(g("reqs")), dash(g("notes"))):
        return None, "advert is not in English"
    if not region_open_to_nigeria(region):
        return None, f"region names another country ({region[:60]})"
    if blocked(apply, cfg) and domain(apply) not in cfg.get("sheet_allowed_domains", []):
        return None, f"sign-up-to-apply board ({domain(apply)})"
    if search_page(apply):
        return None, "search results page, not a single job"
    notes = dash(g("notes"))
    posted = parse_date(g("posted"))
    if not posted and notes:
        m = re.search(r"(posted|published|re-?posted)\s*~?\s*([A-Za-z]{3,9}\s+\d{1,2}|\d{1,2}\s+[A-Za-z]{3,9})", notes, re.I)
        if m:
            posted = parse_date(m.group(2))
    deadline = parse_date(dash(g("deadline")))
    if not deadline:
        m = re.search(r"(closes?|closing|apply by|deadline)\s*:?\s*([0-9]{1,2}\s+[A-Za-z]{3,9}(?:\s+\d{4})?|[A-Za-z]{3,9}\s+\d{1,2}(?:,?\s*\d{4})?)",
                      notes + " " + dash(g("reqs")), re.I)
        if m:
            deadline = parse_date(m.group(2))
    checked = parse_date(g("checked"))
    exp_raw = dash(g("experience"))
    jt = job_type(dash(g("jtype")), exp_raw, title)
    experience = exp_raw
    if exp_raw and job_type(exp_raw) and re.fullmatch(r"(full|part)[\s-]?time|contract(or)?|freelance|internship|not stated", exp_raw, re.I):
        experience = ""
    reqs = dash(g("reqs"))
    salary = dash(g("salary")) or salary_from(reqs, notes)
    if salary.lower() in ("not stated", "not disclosed", "not specified", "competitive"):
        salary = ""
    bullets = [dash(g(k)) for k in ("b1", "b2", "b3", "b4") if dash(g(k))] or bullets_from_text(reqs)
    howto = dash(g("howto"))
    if howto and len(bullets) < 4 and not re.match(r"(employer|apply on|ats|form)\b", howto, re.I):
        bullets.append("How to apply: " + howto[0].lower() + howto[1:])
    fam = dash(g("family"))
    family = fam if fam in FAMILIES else TAB_FAMILY.get(tab.strip().lower(), "")
    if (is_micro1 or is_mercor) and not family:
        family = next((f for pat, f in MICRO1_FIELD_FAMILY if re.search(pat, f"{fam} {title}", re.I)), "Data & Product")
    j = {
        "title": title, "company": company, "region": region,
        "type": jt, "experience": experience, "salary": salary, "bullets": bullets,
        "why": dash(g("why")), "apply": apply, "family": family,
        "posted": posted.isoformat() if posted else None,
        "deadline": deadline.isoformat() if deadline else None,
        "checked": checked.isoformat() if checked else None,
        "listed": (checked or today()).isoformat(),
        "source": dash(g("found")) or source_name, "origin": "sheet",
    }
    return j, None


def import_sheet(path, cfg, window_days=None):
    """window_days=None imports every eligible row; 2 = rows posted today or yesterday."""
    live = load(F_LIVE, {"listings": []})
    archive = load(F_ARCHIVE, {"listings": []})
    have = {j["id"] for j in live["listings"] + live.get("pending", []) + archive["listings"]}
    have_keys = {dupe_key(j["title"], j["company"]) for j in live["listings"]}
    added, skipped = [], []
    t0 = today()
    name = os.path.basename(path)
    for tab, hm, vals, links in read_rows(path):
        j, why = row_to_listing(tab, hm, vals, links, cfg, "ERJ research")
        if not j:
            if why and clean(vals[hm.get("title", 0)] if hm.get("title", 0) < len(vals) else ""):
                skipped.append({"title": clean(vals[hm["title"]]), "reason": why, "file": name})
            continue
        if window_days is not None:
            p = parse_date(j["posted"])
            if not p or (t0 - p).days >= window_days or p > t0:
                continue
        j["id"] = make_id(j["apply"], j["title"], j["company"])
        k = dupe_key(j["title"], j["company"])
        if j["id"] in have or k in have_keys:
            continue
        j["added"] = t0.isoformat()
        finalise(j, cfg)
        live["listings"].append(j)
        have.add(j["id"]); have_keys.add(k)
        added.append(j["title"] + " — " + j["company"])
    save(F_LIVE, live)
    return added, skipped


def cmd_inbox(cfg):
    os.makedirs(INBOX, exist_ok=True)
    done = os.path.join(INBOX, "done")
    report = []
    for f in sorted(os.listdir(INBOX)):
        p = os.path.join(INBOX, f)
        if not os.path.isfile(p) or not f.lower().endswith((".xlsx", ".csv")) or f.startswith(("~$", ".")):
            continue
        # A file named after-YYYY-MM-DDTHH_....xlsx waits in the inbox until that hour (WAT),
        # so one sheet can be split between the morning and the evening run.
        hold = re.match(r"after-(\d{4}-\d{2}-\d{2})(?:T(\d{2}))?", f, re.I)
        if hold:
            at = dt.datetime.fromisoformat(hold.group(1) + "T" + (hold.group(2) or "00") + ":00:00+01:00")
            if dt.datetime.now(dt.timezone.utc) < at:
                print(f"inbox: {f}: held until {at.isoformat()}")
                continue
        # A file named ..._ALL.xlsx or ..._BACKFILL.xlsx imports every eligible row, whatever its date.
        everything = re.search(r"(^|[_\- ])(all|backfill)([_\- .]|$)", f, re.I)
        added, skipped = import_sheet(p, cfg, window_days=None if everything else cfg["sheet_window_days"])
        report.append({"file": f, "added": added, "skipped": skipped[:200]})
        os.makedirs(done, exist_ok=True)
        stamp = today().isoformat()
        shutil.move(p, os.path.join(done, f"{stamp}_{f}"))
        print(f"inbox: {f}: {len(added)} added, {len(skipped)} turned away")
    return report


# ─────────────────────────────────────────────────────────────── feeds

BROWSER_UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/126.0 Safari/537.36")


def firecrawl_get_json(url):
    """For sources that refuse GitHub's servers (micro1 answers 403): read the same public URL
    through Firecrawl. Only used when the FIRECRAWL_API_KEY Actions secret exists and the direct
    request was refused. Returns parsed JSON, or None when no key is set."""
    key = os.environ.get("FIRECRAWL_API_KEY", "").strip()
    if not key:
        return None
    last = None
    for ver in ("v2", "v1"):
        try:
            req = urllib.request.Request(
                f"https://api.firecrawl.dev/{ver}/scrape",
                data=json.dumps({"url": url, "formats": ["markdown"], "maxAge": 0}).encode(),
                headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=90) as r:
                d = json.loads(r.read().decode("utf-8", "replace"))
            md = ((d.get("data") or {}).get("markdown")) or ""
            m = re.search(r"```json\s*(.*?)\s*```", md, re.S)
            return json.loads(m.group(1) if m else md)
        except Exception as e:
            last = e
    raise last


def get_json(url, timeout=30, tries=3):
    """GET JSON, retrying twice: one slow or refused answer should not empty a source for the day."""
    headers = {"User-Agent": BROWSER_UA, "Accept": "application/json, text/plain, */*"}
    if "micro1.ai" in url:
        headers.update({"Origin": "https://refer.micro1.ai", "Referer": "https://refer.micro1.ai/", "x-custom-lang": "en"})
    last = None
    for n in range(tries):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as e:
            last = e
            if e.code in (400, 401, 404, 410):
                break
            if e.code in (403, 429) and os.environ.get("FIRECRAWL_API_KEY"):
                break  # this host refuses GitHub's servers: go straight to the Firecrawl route
        except Exception as e:  # timeouts, resets
            last = e
        __import__("time").sleep(4 * (n + 1))
    if os.environ.get("FIRECRAWL_API_KEY") and not (isinstance(last, urllib.error.HTTPError) and last.code in (400, 401, 404, 410)):
        try:
            got = firecrawl_get_json(url)
            if got is not None:
                return got
        except Exception:
            pass
    raise last


def post_json(url, body, timeout=30):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={
        "User-Agent": BROWSER_UA, "Accept": "application/json", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


AGGREGATORS = {"Remotive", "Jobicy", "We Work Remotely", "Remotiko", "MyJobMag", "Moledao"}


def feed_wwr(cfg):
    """We Work Remotely's public RSS (free, no key). Each item carries a <region>;
    the strict aggregator rule still decides, so only roles whose region names
    the world, Africa or Nigeria get through."""
    import xml.etree.ElementTree as ET
    req = urllib.request.Request("https://weworkremotely.com/remote-jobs.rss",
                                 headers={"User-Agent": BROWSER_UA, "Accept": "application/rss+xml, text/xml, */*"})
    with urllib.request.urlopen(req, timeout=30) as r:
        root = ET.fromstring(r.read())
    for it in root.iter("item"):
        g = lambda t: (it.findtext(t) or "").strip()
        raw = html.unescape(g("title"))
        company, _, title = raw.partition(": ")
        if not title:
            company, title = "", raw
        yield {
            "title": title, "company": company, "location": g("region"), "desc": g("description"),
            "type": job_type(g("type")), "posted": parse_date(g("pubDate")), "apply": g("link"),
            "source": "We Work Remotely", "category": g("category"),
        }


def feed_remotive(cfg):
    d = get_json("https://remotive.com/api/remote-jobs?limit=300")
    for x in d.get("jobs", []):
        yield {
            "title": x.get("title"), "company": x.get("company_name"),
            "location": x.get("candidate_required_location"), "desc": x.get("description"),
            "type": job_type(x.get("job_type")), "salary": clean(x.get("salary")),
            "posted": parse_date(x.get("publication_date")), "apply": x.get("url"),
            "source": "Remotive", "category": x.get("category"),
        }


def feed_jobicy(cfg):
    d = get_json("https://jobicy.com/api/v2/remote-jobs?count=100")
    for x in d.get("jobs", []):
        yield {
            "title": html.unescape(x.get("jobTitle") or ""), "company": x.get("companyName"),
            "location": x.get("jobGeo"), "desc": x.get("jobDescription"),
            "type": job_type(" ".join(x.get("jobType") or [])), "level": x.get("jobLevel"),
            "salary": fmt_money(x.get("salaryMin"), x.get("salaryMax"), x.get("salaryCurrency"), x.get("salaryPeriod")),
            "posted": parse_date(x.get("pubDate")), "apply": x.get("url"), "source": "Jobicy",
        }


def feed_greenhouse(slug, eu=False):
    host = "boards-api.eu.greenhouse.io" if eu else "boards-api.greenhouse.io"
    d = get_json(f"https://{host}/v1/boards/{slug}/jobs?content=true")
    for x in d.get("jobs", []):
        offices = " / ".join(o.get("name", "") for o in (x.get("offices") or []))
        yield {
            "title": x.get("title"), "company": x.get("company_name") or slug,
            "location": ((x.get("location") or {}).get("name") or "") + (" / " + offices if offices else ""),
            "desc": x.get("content"), "posted": parse_date(x.get("first_published")),
            "deadline": parse_date(x.get("application_deadline")),
            "apply": x.get("absolute_url"), "source": "Greenhouse", "ats_id": str(x.get("id")),
        }


def feed_lever(slug):
    d = get_json(f"https://api.lever.co/v0/postings/{slug}?mode=json")
    for x in d:
        c = x.get("categories") or {}
        lists = "".join(f"<h3>{l.get('text','')}</h3><ul>{l.get('content','')}</ul>" for l in x.get("lists") or [])
        sr = x.get("salaryRange") or {}
        yield {
            "title": x.get("text"), "company": slug,
            "location": " / ".join(c.get("allLocations") or [c.get("location") or ""]),
            "desc": (x.get("description") or "") + lists, "type": job_type(c.get("commitment")),
            "salary": fmt_money(sr.get("min"), sr.get("max"), sr.get("currency"), sr.get("interval", "").replace("per-", "")),
            "posted": parse_date(x.get("createdAt")), "apply": x.get("hostedUrl"),
            "source": "Lever", "ats_id": x.get("id"),
        }


def feed_ashby(slug):
    d = get_json(f"https://api.ashbyhq.com/posting-api/job-board/{urllib.parse.quote(slug)}?includeCompensation=true")
    for x in d.get("jobs", []):
        if x.get("isListed") is False:
            continue
        locs = [x.get("location") or ""] + [s.get("location", "") for s in (x.get("secondaryLocations") or []) if isinstance(s, dict)]
        label = {"Remote": "Remote — ", "Hybrid": "Hybrid — ", "OnSite": "On-site — "}.get(x.get("workplaceType"), "")  # the employer's own setting
        if locs[0].strip().lower() == "remote" and label.startswith("Remote"):
            label = ""  # "Remote — Remote" hid the advert's own "work from anywhere" from the rules
        comp = (x.get("compensation") or {}).get("scrapeableCompensationSalarySummary") or \
               (x.get("compensation") or {}).get("compensationTierSummary") or ""
        yield {
            "title": x.get("title"), "company": slug,
            "location": label + " / ".join(l for l in locs if l), "desc": x.get("descriptionHtml"),
            "type": job_type(x.get("employmentType")), "salary": clean(comp),
            "posted": parse_date(x.get("publishedAt")), "apply": x.get("jobUrl"),
            "source": "Ashby", "ats_id": x.get("id"),
        }


def feed_breezy(slug):
    d = get_json(f"https://{slug}.breezy.hr/json")
    for x in d:
        locs = x.get("locations") or [x.get("location") or {}]
        loc = " / ".join(clean((l or {}).get("name")) for l in locs)
        yield {
            "title": re.sub(r"^[A-Z]-?CPT-\d+\s*|^CPT-\d+\s*", "", x.get("name") or ""),
            "company": ((x.get("company") or {}).get("name")) or slug, "location": loc, "desc": "",
            "type": job_type(((x.get("type") or {}).get("name"))), "salary": clean(x.get("salary")),
            "posted": parse_date(x.get("published_date")), "apply": x.get("url"),
            "source": "Breezy", "ats_id": x.get("id"),
        }


MICRO1_FAMILY = {
    "law": "Legal", "software-engineering": "Tech & IT", "ai-machine-learning": "Tech & IT", "robotics": "Tech & IT",
    "applied-engineering": "Tech & IT", "cybersecurity": "Tech & IT", "data-analysis": "Data & Product",
    "sciences-research": "Data & Product", "finance": "Finance & Accounting", "business-operations": "Executive & Operations",
    "sales-marketing": "Marketing & Creative", "arts-design": "Marketing & Creative", "education": "Tutoring & Teaching",
    "humanities": "Tutoring & Teaching", "language-audio": "Tutoring & Teaching",
}
FOREIGN_LANGUAGE = re.compile(
    r"\b(korean|japanese|chinese|mandarin|cantonese|hindi|bengali|urdu|arabic|hebrew|turkish|russian|ukrainian|polish|"
    r"german|dutch|swedish|norwegian|danish|finnish|italian|spanish|portuguese|vietnamese|thai|indonesian|malay|tagalog|"
    r"filipino|greek|czech|romanian|hungarian|persian|farsi|swahili|amharic|zulu|afrikaans|tamil|telugu|marathi|gujarati|"
    r"punjabi|burmese|khmer|lao|nepali|sinhala|serbian|croatian|bulgarian|slovak|french|wolof|deutsch|espanol|portugues|francais)\b", re.I)
EITHER_ENGLISH = re.compile(r"\benglish or (" + FOREIGN_LANGUAGE.pattern + r")", re.I)  # English alone is enough
LICENSED = re.compile(r"\b(attorney|litigator|bar[- ]admitted|licensed|board[- ]certified|cpa\b|us gov|government|federal|"
                      r"(british|american|australian|canadian|irish|scottish) english)\b", re.I)


MICRO1_PREFERS = re.compile(r"\bUSA? (candidates?|applicants?) preferred\b", re.I)  # a preference, not a limit


def feed_micro1(code):
    """micro1 jobs straight from the public list behind ERJ's referral page. Every apply
    link carries the referral code, so applications are credited to ERJ automatically."""
    page, seen = 1, 0
    while True:
        d = get_json(f"https://prod-api.micro1.ai/api/v1/job/portal/referral/{code}/jobs?page={page}&limit=100")
        rows = d.get("data") or []
        for x in rows:
            hr = x.get("ideal_hourly_rate") or {}
            sal = fmt_money(hr.get("min"), hr.get("max"), "USD", "hour") if hr else ""
            if not sal and x.get("ideal_yearly_compensation"):
                yc = x["ideal_yearly_compensation"]
                sal = fmt_money(yc.get("min"), yc.get("max"), "USD", "year")
            skills = [clean(k) for k in (x.get("skills") or []) if clean(k)]
            yield {
                "title": x.get("job_name"), "company": "micro1",
                "location": "Remote — worldwide (micro1 global expert network)",
                "location_type": x.get("location_type"),
                "desc": "", "skills": skills[:4], "domain": x.get("domain_slug"),
                "type": job_type(x.get("engagement_type") or "") or "Contract",
                "salary": sal, "posted": parse_date(x.get("date_posted")),
                "apply": x.get("apply_url"), "source": "micro1 (ERJ referral)", "ats_id": x.get("job_id"),
                "openings": x.get("no_of_openings"),
            }
        seen += len(rows)
        if not rows or seen >= (d.get("total") or 0):
            break
        page += 1


def feed_workable(slug):
    d = get_json(f"https://apply.workable.com/api/v1/widget/accounts/{slug}?details=true")
    for x in d.get("jobs", []):
        locs = x.get("locations") or [{"country": x.get("country"), "city": x.get("city")}]
        where = " / ".join(clean(", ".join(v for v in (l.get("city"), l.get("country")) if v)) for l in locs)
        remote = str(x.get("telecommuting")).lower() == "true"
        yield {
            "title": x.get("title"), "company": d.get("name") or slug,
            "location": ("Remote — " if remote else "") + where, "desc": x.get("description") or "",
            "type": job_type(x.get("employment_type")), "posted": parse_date(x.get("published_on") or x.get("created_at")),
            "apply": x.get("url") or x.get("shortlink"), "source": "Workable", "remote": remote,
        }


def _get_page(u, n=800_000):
    req = urllib.request.Request(u, headers={"User-Agent": BROWSER_UA})
    with urllib.request.urlopen(req, timeout=25) as r:
        return r.read(n).decode("utf-8", "replace")


CLOSED_PAGE = re.compile(
    r"no longer accepting applications|applications? (are |is )?(now |currently )?closed|"
    r"position (has been|is) (filled|closed)|this (job|role|position) (is|has been) (closed|filled)", re.I)


def _page_postings(u, page, root):
    """One job page -> listings. Reads the schema.org JobPosting the page carries; pages without
    one (a hand-built careers site) are read from the visible title and the chips under it
    ('Virtual Nation · Nigeria · Remote · Full-time'). A page with no posting date
    gives none, and the role is not published: its age cannot be confirmed."""
    from urllib.parse import urlparse
    if CLOSED_PAGE.search(page):
        return
    found = False
    for block in re.findall(r'(?is)<script[^>]+application/ld\+json[^>]*>(.*?)</script>', page):
        try:
            data = json.loads(block.strip())
        except Exception:
            continue
        items = data if isinstance(data, list) else data.get("@graph", [data]) if isinstance(data, dict) else []
        for x in items:
            if not isinstance(x, dict) or x.get("@type") != "JobPosting":
                continue
            found = True
            vt = parse_date(x.get("validThrough"))
            if vt and vt < today():
                continue
            req_locs = x.get("applicantLocationRequirements") or []
            req_locs = req_locs if isinstance(req_locs, list) else [req_locs]
            names = [clean(l.get("name") if isinstance(l, dict) else l) for l in req_locs]
            remote = str(x.get("jobLocationType", "")).upper() == "TELECOMMUTE"
            where = " / ".join(n for n in names if n)
            if not where and not remote:  # an on-site posting names its place under jobLocation
                jl = x.get("jobLocation")
                for l in (jl if isinstance(jl, list) else [jl] if jl else []):
                    ac = ((l or {}).get("address") or {}).get("addressCountry") if isinstance(l, dict) else ""
                    ac = ac.get("name") if isinstance(ac, dict) else ac
                    where = " / ".join(v for v in (where, clean(ac)) if v)
            org = x.get("hiringOrganization") or {}
            pay = x.get("baseSalary") if isinstance(x.get("baseSalary"), dict) else {}
            amt = pay.get("value") if isinstance(pay.get("value"), dict) else {}
            try:
                salary = fmt_money(amt.get("minValue") or amt.get("value"), amt.get("maxValue"), pay.get("currency"), amt.get("unitText"))
            except (TypeError, ValueError):  # pay written as words
                salary = ""
            yield {
                "title": x.get("title"), "company": (org.get("name") if isinstance(org, dict) else org) or urlparse(root).netloc,
                "location": ("Remote — " if remote else "") + (where or ("Worldwide" if remote and not names else "")),
                "desc": x.get("description") or "", "type": job_type(str(x.get("employmentType") or "")),
                "posted": parse_date(x.get("datePosted")), "deadline": vt, "salary": salary,
                "apply": u, "source": "Company site", "remote": remote,
            }
    if found:
        return
    m = re.search(r"(?is)<h1[^>]*>(.*?)</h1>", page)
    if not m:
        return
    title = clean(html_text(m.group(1)))
    tail = re.sub(r"(?is)<svg.*?</svg>", "", page[m.end(): m.end() + 6000])
    chips = [clean(c) for c in re.findall(r"<span[^>]*>\s*([^<]{2,40}?)\s*</span>", tail)][:5]
    blob = " ".join(chips)
    remote = bool(re.search(r"\bremote\b", blob, re.I))
    where = ", ".join(c for c in chips if re.search(r"nigeria|africa|worldwide|global|anywhere|international", c, re.I))
    if not title or not (remote or where):
        return
    body = re.sub(r"(?is)<(script|style|svg)[^>]*>.*?</\1>", " ", page[m.end():])
    yield {
        "title": title, "company": chips[0] if chips else urlparse(root).netloc,
        "location": ("Remote — " if remote else "") + where, "desc": body,
        "type": job_type(blob), "posted": None, "apply": u, "source": "Company site", "remote": remote,
    }


def feed_sitepages(base):
    """Company careers pages on their own website (no ATS). Job pages are found
    through the site's sitemap (or the links on the careers page) and read by _page_postings."""
    from urllib.parse import urljoin, urlparse
    base = base if base.startswith("http") else "https://" + base
    root = "{0.scheme}://{0.netloc}".format(urlparse(base))
    path = urlparse(base).path.rstrip("/") or "/careers"
    urls = []
    try:  # a careers page that says applications are closed publishes nothing until it reopens
        if CLOSED_PAGE.search(_get_page(base)):
            return
    except Exception:
        pass
    for sm in (root + "/sitemap.xml", root + "/sitemap_index.xml"):
        try:
            xml = _get_page(sm)
        except Exception:
            continue
        locs = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", xml)
        for sub in [l for l in locs if l.endswith(".xml")][:5]:
            try:
                locs += re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", _get_page(sub))
            except Exception:
                pass
        urls += [l for l in locs if urlparse(l).path.rstrip("/").startswith(path + "/")]
        if urls:
            break
    if not urls:
        page = _get_page(base)
        urls = [urljoin(base, h) for h in re.findall(r'href="([^"#?]+)"', page)
                if urlparse(urljoin(base, h)).path.rstrip("/").startswith(path + "/")]
    seen = set()
    for u in urls[:60]:
        if u in seen:
            continue
        seen.add(u)
        try:
            page = _get_page(u)
        except Exception:
            continue
        yield from _page_postings(u, page, root)


# Job boards read through their list pages: (list page, pages to read, link to one job)
BOARDS = {
    "MyJobMag": ("https://www.myjobmag.com/jobs-by-type/remote{}", ["", "/2", "/3"], r"/job/[a-z0-9-]+"),
    "Moledao": ("https://moledao.io/jobs/remote/{}", ["", "?current=2", "?current=3", "?current=4"], r"/jobs/[^/\"]+/[^/\"]+/\w+/"),
}
BOARD_HOSTS = ("myjobmag.com", "moledao.io")


def advert_only(page):
    """The employer's own words on a board page: the JobPosting description, without the board's
    menus and labels ("Remote Jobs in Nigeria", "Worldwide"), which are not proof. "" when there is none."""
    return "\n".join(html_text(x["desc"]) for x in _page_postings("", page, "") if x["desc"] and x["posted"])


def feed_board(name, own_sites=()):
    """A public job board: its newest remote roles, each read from its own page. A role that sends
    people to a careers site we know (own_sites) is linked to, and checked on, that site instead."""
    from urllib.parse import urljoin
    base, pages, link = BOARDS[name]
    urls = []
    for p in pages:
        u = base.format(p)
        urls += [urljoin(u, h) for h in re.findall(r'href="((?:https?://[^/"]+)?' + link + r')"', _get_page(u))]

    def read(u):
        try:
            page = _get_page(u)
        except Exception:
            return []
        site = next((b for b in own_sites if re.search(r" on (www\.)?" + re.escape(domain(b)) + "<", page)), "")
        return [{**x, "site": site} for x in _page_postings(u, page, u) if x["remote"]]

    roles = {}  # careers site -> {role title: its page}; such a site may only fill in inside a browser

    def on_site(site, title):
        if site not in roles:
            text = (scrape_page(site) or {}).get("text", "")
            roles[site] = {fold(t): h for t, h in re.findall(r"\*\*([^*\n]+)\*\*[^\[\]]*\]\((https?://[^)\s]+)\)", text)}
        return roles[site].get(fold(title))

    with ThreadPoolExecutor(max_workers=4) as ex:
        for rows in ex.map(read, dict.fromkeys(urls)):
            for x in rows:
                if x["site"]:
                    x["apply"] = on_site(x["site"], x["title"])
                    if not x["apply"]:
                        continue
                wide = x["location"].count(" / ") > 20  # Moledao writes "Worldwide" as a list of some 55 countries
                yield {**x, "source": name, "location": "Remote — Worldwide" if wide else x["location"]}


def feed_jazzhr(slug):
    """JazzHR boards (name.applytojob.com): the board lists every role; each role page carries its own JobPosting."""
    base = f"https://{slug}.applytojob.com"
    page = _get_page(base + "/apply")
    seen = set()
    for h in re.findall(r'href="(https://[a-z0-9\-]+\.applytojob\.com/apply/[A-Za-z0-9]+/[^"#?]+|/apply/[A-Za-z0-9]+/[^"#?]+)"', page):
        u = h if h.startswith("http") else base + h
        if u in seen:
            continue
        seen.add(u)
        if len(seen) > 80:
            break
        try:
            yield from _page_postings(u, _get_page(u), base)
        except Exception:
            continue


def feed_bamboohr(slug):
    """BambooHR careers pages (name.bamboohr.com/careers): a public JSON list, one detail call per role."""
    base = f"https://{slug}.bamboohr.com/careers"
    for r in (get_json(base + "/list").get("result") or []):
        try:
            d = ((get_json(f"{base}/{r['id']}/detail").get("result") or {}).get("jobOpening")) or {}
        except Exception:
            continue
        if d.get("jobOpeningStatus") not in (None, "Open"):
            continue
        loc = d.get("location") or {}
        where = ", ".join(v for v in (clean(loc.get("city")), clean(loc.get("state")), clean(loc.get("addressCountry"))) if v)
        remote = str(d.get("locationType") or r.get("locationType")) == "1" or str(r.get("isRemote")).lower() == "true"
        yield {
            "title": clean(d.get("jobOpeningName") or r.get("jobOpeningName")), "company": slug,
            "location": ("Remote — " + where if remote and where else "Remote" if remote else where), "desc": d.get("description") or "",
            "type": job_type(d.get("employmentStatusLabel")), "posted": parse_date(d.get("datePosted")),
            "apply": d.get("jobOpeningShareUrl") or f"{base}/{r['id']}", "source": "BambooHR",
            "ats_id": str(r.get("id")), "remote": remote,
        }


def feed_workday(spec):
    """Workday career sites ("host/site", e.g. rockymountain.wd1.myworkdayjobs.com/rmi) through the
    public search the page itself uses. Two searches (Nigeria, Africa); each role's own page gives the
    posting date, location and remote type."""
    host, _, site = spec.partition("/")
    tenant = host.split(".")[0]
    api = f"https://{host}/wday/cxs/{tenant}/{site}"
    seen = set()
    for q in ("Nigeria", "Africa"):
        for offset in (0, 20, 40):
            rows = (post_json(api + "/jobs", {"appliedFacets": {}, "limit": 20, "offset": offset, "searchText": q}).get("jobPostings")) or []
            for r in rows:
                path = r.get("externalPath")
                if not path or path in seen:
                    continue
                seen.add(path)
                try:
                    info = (get_json(api + path).get("jobPostingInfo")) or {}
                except Exception:
                    continue
                locs = [clean(info.get("location"))] + [clean(l) for l in (info.get("additionalLocations") or [])]
                remote = "remote" in (clean(info.get("remoteType")) + " " + clean(r.get("locationsText"))).lower()
                yield {
                    "title": clean(info.get("title") or r.get("title")), "company": host.split(".")[0],
                    "location": (("Remote — " if remote else "") + " / ".join(l for l in locs if l)).strip(" —") or ("Remote" if remote else ""),
                    "desc": info.get("jobDescription") or "", "type": job_type(info.get("timeType")),
                    "posted": parse_date(info.get("startDate")), "apply": info.get("externalUrl") or f"https://{host}/{site}{path}",
                    "source": "Workday", "ats_id": clean(info.get("jobReqId")), "remote": remote,
                }
            if len(rows) < 20:
                break


def feed_brightbeam(old):
    """BrightBeam (virtual staffing, one page per role). The pages show no date, so the date is the one
    the employer's own sitemap gives the page. It moves when a page is edited, so roles that were
    up before we added the source (`old` in config.json) never come in as new."""
    root = "https://apply.brightbeam.io/"
    for slug, day in re.findall(r"<loc>" + root + r"([\w-]+)</loc>\s*<lastmod>(\d{4}-\d\d-\d\d)", _get_page(root + "sitemap.xml")):
        posted = parse_date(day)
        if slug in old or (today() - posted).days > 7:
            continue
        page = _get_page(root + slug)
        advert = re.search(r"(?is)<h1[^>]*>(.*?)</h1>(.*?)<main", page)
        if not advert or CLOSED_PAGE.search(page):
            continue
        chips = [clean(html_text(c)) for c in re.findall(r'(?s)<span class="[^"]*border-border px-2.5[^"]*">(.*?)</span>', advert[2])]
        needs = re.search(r"(?s)>Requirements</div>(.*?)</div>", advert[2])
        remote = "Remote" in chips
        yield {
            "title": html_text(advert[1]), "company": "BrightBeam", "desc": needs[1] if needs else advert[2],
            "location": ("Remote" if remote else "") + (" — Worldwide" if REACH.search(fold(html_text(advert[2]))) else ""),
            "type": job_type(" ".join(chips)), "salary": next((c for c in chips if "$" in c), ""),
            "posted": posted, "apply": root + slug, "source": "Company site", "remote": remote,
        }


def feed_remotiko():
    """Remotiko (WordPress job board): each listing carries the employer's own apply link and a
    location line. It is an aggregator, so the strict aggregator rule decides what is eligible."""
    import html as _html
    for page in (1, 2, 3):
        try:
            rows = get_json("https://remotiko.com/wp-json/wp/v2/job-listings?per_page=100&page=%d"
                            "&_fields=id,date,link,title,content,meta" % page)
        except urllib.error.HTTPError as e:
            if e.code == 400:  # past the last page
                break
            raise
        if not rows:
            break
        for x in rows:
            m = x.get("meta") or {}
            if str(m.get("_filled") or "0") not in ("0", ""):
                continue
            apply = clean(m.get("_application"))
            if not apply.startswith("http"):
                continue
            remote = str(m.get("_remote_position") or "") in ("1", "true")
            loc = clean(m.get("_job_location"))
            yield {
                "title": clean(_html.unescape(((x.get("title") or {}).get("rendered")) or "")),
                "company": clean(m.get("_company_name")),
                "location": ("Remote — " + loc if remote and loc else loc or ("Remote" if remote else "")),
                "desc": ((x.get("content") or {}).get("rendered")) or "",
                "posted": parse_date(x.get("date")), "apply": apply, "source": "Remotiko",
                "ats_id": str(x.get("id")), "remote": remote,
            }
        if len(rows) < 100:
            break


def iter_feeds(cfg, log):
    f = cfg["feeds"]
    jobs = []
    plan = []
    if f.get("remotive"):
        plan.append(("Remotive", lambda: feed_remotive(cfg)))
    if f.get("jobicy"):
        plan.append(("Jobicy", lambda: feed_jobicy(cfg)))
    if f.get("weworkremotely"):
        plan.append(("We Work Remotely", lambda: feed_wwr(cfg)))
    for b in f.get("greenhouse", []):
        name, eu = (b[:-3], True) if b.endswith("@eu") else (b, False)
        plan.append((f"greenhouse:{b}", lambda n=name, e=eu: feed_greenhouse(n, e)))
    for b in f.get("lever", []):
        plan.append((f"lever:{b}", lambda n=b: feed_lever(n)))
    for b in f.get("ashby", []):
        plan.append((f"ashby:{b}", lambda n=b: feed_ashby(n)))
    for b in f.get("breezy", []):
        plan.append((f"breezy:{b}", lambda n=b: feed_breezy(n)))
    for b in f.get("workable", []):
        plan.append((f"workable:{b}", lambda n=b: feed_workable(n)))
    for b in f.get("bamboohr", []):
        plan.append((f"bamboohr:{b}", lambda n=b: feed_bamboohr(n)))
    for b in f.get("jazzhr", []):
        plan.append((f"jazzhr:{b}", lambda n=b: feed_jazzhr(n)))
    for b in f.get("workday", []):
        plan.append((f"workday:{b}", lambda n=b: feed_workday(n)))
    if f.get("remotiko"):
        plan.append(("Remotiko", lambda: feed_remotiko()))
    if f.get("brightbeam"):
        plan.append(("BrightBeam", lambda: feed_brightbeam(f["brightbeam"]["old"])))
    own = f.get("sitepages", [])
    for b in f.get("boards", []):
        plan.append((f"board:{b}", lambda n=b: feed_board(n, own)))
    for b in f.get("sitepages", []):
        plan.append((f"site:{b}", lambda n=b: feed_sitepages(n)))
    if (f.get("micro1") or {}).get("fetch") and f["micro1"].get("referral_code"):
        plan.append(("micro1", lambda c=f["micro1"]["referral_code"]: feed_micro1(c)))

    def run(item):
        name, fn = item
        try:
            return name, list(fn()), None
        except Exception as e:  # one dead feed never stops the run
            return name, [], f"{type(e).__name__}: {e}"[:200]

    health = load(F_HEALTH, {})
    stamp = today().isoformat()
    with ThreadPoolExecutor(max_workers=6) as ex:
        for name, items, err in ex.map(run, plan):
            log["feeds"][name] = err or f"{len(items)} listings read"
            jobs.extend(items)
            h = health.get(name) or {}
            h.update({"read": len(items), "error": err, "checked": stamp})
            if err or not items:
                h["quiet_days"] = (h.get("quiet_days") or 0) + (0 if h.get("last_day") == stamp else 1)
            else:
                h["quiet_days"] = 0
                h["last_ok"] = stamp
            h["last_day"] = stamp
            health[name] = h
    for name in [n for n in health if n not in {p[0] for p in plan}]:
        del health[name]  # a source taken out of config.json leaves the report
    save(F_HEALTH, health)
    return jobs


def page_description(url):
    """Some boards (Breezy) list jobs without the description: read it off the job page."""
    if "breezy.hr/p/" not in url:
        return ""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=20) as r:
            page = r.read(600_000).decode("utf-8", "replace")
        m = re.search(r'(?is)<div class="description">(.*?)</div>\s*</div>', page)
        return m.group(1) if m else ""
    except Exception:
        return ""


def company_name(raw, cfg):
    raw = clean(raw)
    return cfg.get("company_names", {}).get(raw, raw.replace("-", " ").title() if raw.islower() else raw)


def cmd_fetch(cfg, log):
    live = load(F_LIVE, {"listings": []})
    archive = load(F_ARCHIVE, {"listings": []})
    have = {j["id"] for j in live["listings"] + live.get("pending", []) + archive["listings"]}
    have_keys = {dupe_key(j["title"], j["company"]) for j in live["listings"]}
    t0 = today()
    added, turned = 0, {}
    per_co = {}
    for j in live["listings"]:
        if j.get("added") == t0.isoformat() and j.get("origin") == "feed":
            per_co[j["company"]] = per_co.get(j["company"], 0) + 1
    feed = sorted(iter_feeds(cfg, log), key=lambda x: x.get("posted") or dt.date.min, reverse=True)
    for x in feed:
        title, apply = clean(x.get("title")), mercor_referral(x.get("apply"), cfg)
        if not title or not apply:
            continue
        posted = x.get("posted")
        if not posted or (t0 - posted).days > cfg["feed_max_age_days"]:
            continue  # feeds carry old evergreen posts; only fresh roles go on the board
        jid = make_id(apply, title, x.get("company"))
        if jid in have:
            continue
        ok, why = location_ok(x.get("location"), x.get("desc"), strict=x["source"] in AGGREGATORS)
        if ok and x["source"] not in AGGREGATORS and office_role(x.get("location"), title, x.get("desc")):
            ok, why = False, "office role in one place, not remote"
        if ok and (blocked(apply, cfg) or search_page(apply)):
            ok, why = False, "sign-up-to-apply board"
        if ok and re.search(r"\b(" + OTHER_COUNTRIES + r")\b", title, re.I) and not re.search(r"nigeria|africa|worldwide|global", title, re.I):
            ok, why = False, "title names another country or region"
        if ok and re.search(r"\b(english to|to english)\b", title, re.I) and not re.search(r"yoruba|igbo|hausa|pidgin|french", title, re.I):
            ok, why = False, "translation role for another language"
        if ok and x.get("source", "").startswith("micro1"):
            if x.get("location_type") in ("hybrid", "onsite", "on-site"):
                ok, why = False, "micro1 role is not fully remote"
            elif FOREIGN_LANGUAGE.search(title):
                ok, why = False, "needs another language"
            elif LICENSED.search(title):
                ok, why = False, "needs a licence or clearance from another country"
        if ok and x.get("source") == "Workable" and not x.get("remote"):
            ok, why = False, "Workable role is not remote"
        if ok and not_english(title, x.get("desc"), " ".join(x.get("skills") or [])):
            ok, why = False, "advert is not in English"
        if ok and re.search(cfg["title_exclude"], title, re.I):
            ok, why = False, "outside the board's scope"
        if x.get("deadline") and x["deadline"] < t0:
            ok, why = False, "deadline passed"
        if not ok:
            turned[why] = turned.get(why, 0) + 1
            continue
        company = company_name(x.get("company"), cfg)
        k = dupe_key(title, company)
        if k in have_keys:
            continue
        per_co[company] = per_co.get(company, 0) + 1
        cap = cfg.get("company_daily_caps", {}).get(company, cfg.get("feed_max_per_company"))
        if cap is not None and per_co[company] > cap:  # no cap set = take every eligible role
            continue
        if x.get("source") == "We Work Remotely":
            apply = with_referral(direct_link(apply, cfg, title) or apply, cfg)
        desc = x.get("desc") or page_description(apply)
        j = {
            "id": jid, "title": title, "company": company,
            "region": clean(x.get("location")) or "Worldwide",
            "type": x.get("type") or job_type(title, html_text(desc)[:600]),
            "experience": experience_from(desc, x.get("level", "")),
            "salary": x.get("salary") or salary_from(desc),
            "bullets": x.get("skills") or bullets_from_html(desc),
            "apply": apply, "posted": posted.isoformat(),
            "deadline": x["deadline"].isoformat() if x.get("deadline") else None,
            "checked": t0.isoformat(), "added": t0.isoformat(), "listed": t0.isoformat(),
            "source": x["source"], "origin": "feed", "ats_id": x.get("ats_id"),
            "family": MICRO1_FAMILY.get(x.get("domain") or "", ""),
        }
        if x.get("openings"):
            j["bullets"] = (j["bullets"] + [f"{x['openings']} openings"])[:4]
        finalise(j, cfg)
        live["listings"].append(j)
        have.add(jid); have_keys.add(k)
        added += 1
        log["added"].append(f"{title} — {company} ({x['source']})")
        if cfg.get("feed_max_new_per_day") is not None and added >= cfg["feed_max_new_per_day"]:
            break
    log["turned_away"] = turned
    save(F_LIVE, live)
    print(f"fetch: {added} added; turned away: {sum(turned.values())}")


# ─────────────────────────────────────────────── link check and expiry

CLOSED_TEXT = re.compile(
    r"(no longer accepting applications|this job (has )?(expired|is closed|is no longer)|job (has been )?closed|"
    r"position (has been )?filled|no longer available|this (posting|position|vacancy) (has )?(closed|expired)|"
    r"job not found|page not found|the job you are looking for|applications? (are|is) (now )?closed|"
    r"listing (has )?expired|vacancy (has )?(closed|expired))", re.I)


_MICRO1_CACHE = {}


def micro1_ids(code):
    if code not in _MICRO1_CACHE:
        _MICRO1_CACHE[code] = {x["ats_id"] for x in feed_micro1(code)}
    return _MICRO1_CACHE[code]


def ats_open_ids(j):
    """For ATS links, ask the board API whether the job is still listed."""
    u = j["apply"]
    try:
        m = re.search(r"greenhouse\.io/([^/]+)/jobs/(\d+)", u)
        if m:
            eu = ".eu." in u
            ids = {str(x["id"]) for x in get_json(
                f"https://boards-api{'.eu' if eu else ''}.greenhouse.io/v1/boards/{m.group(1)}/jobs")["jobs"]}
            return m.group(2) in ids
        m = re.search(r"jobs\.lever\.co/([^/]+)/([0-9a-f-]{36})", u)
        if m:
            return m.group(2) in {x["id"] for x in get_json(f"https://api.lever.co/v0/postings/{m.group(1)}?mode=json")}
        m = re.search(r"jobs\.ashbyhq\.com/([^/]+)/([0-9a-f-]{36})", u)
        if m:
            slug = urllib.parse.unquote(m.group(1))
            ids = {x["id"] for x in get_json(f"https://api.ashbyhq.com/posting-api/job-board/{urllib.parse.quote(slug)}")["jobs"]}
            return m.group(2) in ids
        m = re.search(r"jobs\.micro1\.ai/post/([0-9a-f-]{36})\?referralCode=([0-9a-f-]{36})", u)
        if m:
            return m.group(1) in micro1_ids(m.group(2))
        m = re.search(r"https?://([^.]+)\.breezy\.hr/p/([0-9a-f]+)", u)
        if m:
            return m.group(2) in {x["id"] for x in get_json(f"https://{m.group(1)}.breezy.hr/json")}
    except urllib.error.HTTPError as e:
        if e.code in (404, 410):
            return False
        return None
    except Exception:
        return None
    return "n/a"


ATS_HOSTS = re.compile(
    r"greenhouse\.io|lever\.co|ashbyhq\.com|breezy\.hr|workable\.com|smartrecruiters\.com|bamboohr\.com|recruitee\.com|"
    r"rippling\.com|teamtailor\.com|applytojob\.com|jobvite\.com|myworkdayjobs\.com|icims\.com|personio\.|pinpointhq\.com|"
    r"manatal\.com|zohorecruit\.|freshteam\.com|workforcenow\.adp\.com|jazzhr\.com|dover\.com|wellfound\.com/l/|"
    r"micro1\.ai|mercor\.com|typeform\.com|forms\.gle|docs\.google\.com/forms|tally\.so|airtable\.com/app", re.I)


def direct_link(url, cfg, title):
    """Read a job-board page and return the employer's own apply link, or None.
    Used for boards that sit between the reader and the employer (sign-up walls,
    aggregators), so a card always opens where the application actually happens."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": BROWSER_UA, "Accept": "text/html"})
        with urllib.request.urlopen(req, timeout=25) as r:
            body = r.read(600_000).decode("utf-8", "replace")
    except Exception:
        return None
    here = domain(url)
    found = []
    for m in re.finditer(r'<a\b[^>]*href="(https?://[^"]+)"[^>]*>(.*?)</a>', body, re.I | re.S):
        href, text = html.unescape(m.group(1)), html_text(m.group(2)).lower()
        d = domain(href)
        if not d or d == here or d.endswith("." + here) or blocked(href, cfg):
            continue
        if re.search(r"facebook|twitter|x\.com|linkedin\.com/(company|in|share)|instagram|youtube|whatsapp|t\.me|google\.com/maps", d + href, re.I):
            continue
        score = (2 if ATS_HOSTS.search(href) else 0) + (1 if "apply" in text or "apply" in href.lower() else 0)
        if score:
            found.append((score, href))
    for m in re.finditer(r'"(?:applyUrl|apply_url|applicationUrl|externalApplyUrl|url)"\s*:\s*"(https?:[^"]+)"', body):
        href = m.group(1).replace("\\/", "/")
        if ATS_HOSTS.search(href) and domain(href) != here:
            found.append((3, href))
    if not found:
        return None
    for _, href in sorted(found, key=lambda x: -x[0])[:4]:
        page = read_page(href, scrape=False)  # adverts and related jobs sit on the same page: the title decides
        if page and names_job(title, page):
            return re.sub(r"([?&])(utm_[^=&]+|ref|source)=[^&]*&?", r"\1", href).rstrip("?&")
    return None


def with_referral(apply, cfg):
    """Every platform with a referral programme gets ERJ's referral on every link.
    cfg["referrals"] maps a domain to either a fixed link (replaces the apply link,
    as Mercor does) or a query parameter "name=value" added to the link."""
    apply = mercor_referral(apply, cfg)
    for dom, ref in (cfg.get("referrals") or {}).items():
        if not ref or dom.startswith("_"):
            continue
        d = domain(apply)
        if d == dom or d.endswith("." + dom):
            if ref.startswith("http"):
                return ref
            k, _, v = ref.partition("=")
            if k and v and not re.search(r"[?&]" + re.escape(k) + "=", apply):
                return apply + ("&" if "?" in apply else "?") + k + "=" + urllib.parse.quote(v)
    return apply


def with_code(j, cfg):
    """Platforms whose referral is a code typed at sign-up (no link parameter):
    the card's first bullet tells the applicant the code. cfg["referral_codes"]
    maps a domain to the code."""
    d = domain(j.get("apply") or "")
    for dom, code in (cfg.get("referral_codes") or {}).items():
        if not code or dom.startswith("_"):
            continue
        if d == dom or d.endswith("." + dom):
            b = [x for x in (j.get("bullets") or []) if "referral code" not in x.lower()]
            j["bullets"] = [f"ERJ referral code at sign-up: {code}"] + b[:3]
    return j


def cmd_direct(cfg, log):
    """Swap board links for the employer's own link; take down roles that stay
    behind a sign-up wall. Runs before the link check."""
    live = load(F_LIVE, {"listings": []})
    archive = load(F_ARCHIVE, {"listings": []})
    indirect = set(cfg.get("indirect_domains") or []) | set(cfg.get("sheet_allowed_domains") or [])
    gated = set(cfg.get("gated_domains") or [])
    todo = [j for j in live["listings"] if j["apply"].startswith("http") and
            any(domain(j["apply"]) == b or domain(j["apply"]).endswith("." + b) for b in indirect | gated)]
    with ThreadPoolExecutor(max_workers=6) as ex:
        found = list(ex.map(lambda j: direct_link(j["apply"], cfg, j["title"]), todo))
    t0 = today().isoformat()
    swapped, down = 0, []
    for j, href in zip(todo, found):
        if href:
            j["apply"] = with_referral(href, cfg)
            j["direct"] = True
            swapped += 1
        elif any(domain(j["apply"]) == b or domain(j["apply"]).endswith("." + b) for b in gated):
            j["closed"] = t0
            j["closed_reason"] = "behind a sign-up wall, no direct employer link"
            down.append(j)
    if down:
        ids = {id(j) for j in down}
        live["listings"] = [j for j in live["listings"] if id(j) not in ids]
        archive["listings"].extend(down)
        log.setdefault("closed", []).extend(f"{j['title']} — {j['company']} (sign-up wall)" for j in down)
    for j in live["listings"]:
        j["apply"] = with_referral(j["apply"], cfg)
        with_code(j, cfg)
    save(F_LIVE, live)
    save(F_ARCHIVE, archive)
    print(f"direct: {len(todo)} board links read, {swapped} swapped for the employer's link, {len(down)} taken down (sign-up wall)")


def link_state(j):
    """True = open, False = closed, None = could not tell (kept)."""
    if not j["apply"].startswith("http"):
        return None
    a = ats_open_ids(j)
    if a is not True and a is not False and a != "n/a":
        a = None
    if a in (True, False):
        return a
    try:
        req = urllib.request.Request(j["apply"], headers={"User-Agent": UA, "Accept": "text/html"})
        with urllib.request.urlopen(req, timeout=25) as r:
            body = r.read(400_000).decode("utf-8", "replace")
            final = r.geturl()
        if went_home(j["apply"], final):
            return False
        if re.search(r"[?&]error=true|/jobs/?$|/careers/?$", final) and final.rstrip("/") != j["apply"].rstrip("/"):
            return False
        return not CLOSED_TEXT.search(html_text(body)[:60000])
    except urllib.error.HTTPError as e:
        return False if e.code in (404, 410) else None
    except Exception:
        return None


def cmd_check(cfg, log):
    live = load(F_LIVE, {"listings": []})
    archive = load(F_ARCHIVE, {"listings": []})
    t0 = today().isoformat()
    with ThreadPoolExecutor(max_workers=8) as ex:
        states = list(ex.map(link_state, live["listings"]))
    keep = []
    for j, s in zip(live["listings"], states):
        unseen = (today() - dt.date.fromisoformat(j.get("checked") or j["added"])).days
        if s is False or s is None and unseen > 3:
            j["closed"] = t0
            j["closed_reason"] = "employer page closed" if s is False else "could not confirm it is still open"
            archive["listings"].append(j)
            log["closed"].append(f"{j['title']} — {j['company']}")
        else:
            if s is True:
                j["checked"] = t0
            keep.append(j)
    live["listings"] = keep
    save(F_LIVE, live)
    save(F_ARCHIVE, archive)
    unknown = sum(1 for s in states if s is None)
    print(f"check: {len(states)} checked, {len(log['closed'])} closed, {unknown} could not be read (kept)")


def board_date(j):
    """The date a card shows and sorts by: when the employer posted it, else when it
    first went on the board. The daily link check never moves it."""
    return j.get("posted") or j.get("listed") or j["added"]


def expiry(j, cfg):
    """The day a listing comes off the board: its deadline, or max_age_days after posting if sooner."""
    last = dt.date.fromisoformat(board_date(j)) + dt.timedelta(days=cfg["max_age_days"])
    return min(last, dt.date.fromisoformat(j["deadline"])) if j.get("deadline") else last


OPEN_WORDS = re.compile(r"nigeria|nigerian|lagos|abuja|africa|worldwide|anywhere|global|any country|all countries|"
                        r"international", re.I)


def region_names_nigeria_or_africa(j):
    """The last gate before the page: a role's region must name Nigeria, Africa or worldwide,
    and must pass the country rule. Silence ('Remote') never qualifies, whatever the source."""
    r = j.get("region") or ""
    return bool(OPEN_WORDS.search(r)) and region_open_to_nigeria(r)


# ───────────────────────────────────────────────── the gate: seven rules
# Every role, from every source, passes confirm_role() once before it is shown:
#  1. the employer's own page opens it to Nigeria, Africa or the world ("Remote" alone fails)
#  2. no other country limit: location, licence, clearance, veteran status
#  3. English only (Yoruba, Igbo, Hausa and Pidgin are fine)
#  4. posted within feed_max_age_days when it went up, no company excepted
#  5. it stays while it is open, max_age_days at most (see expiry and cmd_check)
#  6. the apply link opens that exact job
#  7. what cannot be confirmed is not shown

def fold(s):
    """Lower case, no accents, 'U.S.' read as 'us': one spelling for the rules to match."""
    s = unicodedata.normalize("NFKD", str(s or "").replace("₦", " ngn ")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\bu\.\s?s\.?(\s?a\b\.?)?", "us", s)


_COUNTRY = (r"(us|usa|united states|uk|united kingdom|canada|mexico|india|brazil|australia|europe|eu|latam|"
            r"latin america|philippines|south africa)")
LIMIT = re.compile(
    _COUNTRY + r"[- ]based (only|experts?|candidates?|applicants?|professionals?|contractors?|participants?)\b|"
    r"\bmust be " + _COUNTRY + r"[- ]based\b|\b" + _COUNTRY + r"[- ](only|residents?|citizens?|citizenship|persons?)\b|"
    r"\b(experts?|candidates?|applicants?|professionals?|participants?|contributors?|nurses?|you)\b[^.\n]{0,40}"
    r"\b(based|located|resid\w+|living|live) in (the )?" + _COUNTRY + r"\b|"
    r"\b(eligib\w+|authori[sz]\w+) to work in (the )?" + _COUNTRY + r"\b|\bwork (is )?done in the us\b|"
    r"\bacross select countries\b|\bmiddle east (and|&) north africa\b|\b(role|position|job)\b[^.\n]{0,40}\bbased in (the )?" + _COUNTRY + r"\b|"
    r"\b(licen[sc]ed|admitted|barred|bar admission)\b[^.\n]{0,60}\b(us|united states|canada|uk|any state)\b|"
    r"\bus[- ](licen[sc]\w+|board|military|veterans?|army|navy|based experience)\b|\bmilitary veterans?\b|"
    r"\bamerican board of\b|\b(ts/sci|security clearance|active clearance|secret clearance)\b")
_WORLD = r"(worldwide|anywhere|globally|any country|all countries|around the world|nigerian?s?|africans?|africa)"
REACH = re.compile(
    r"\b(open to|hir(e|es|ing)|recruit\w*|candidates?|applicants?|applications?|based|locat\w+|liv(e|ing)|resid\w+|"
    r"work(ing)?|remote(ly)?|talent)\b[^.\n]{0,70}\b" + _WORLD + r"\b(?!\s+(in|within|across)\s+(?!the world|nigeria|africa))"
    r"(?!\s+(distributed|diverse|recogni\w+|known|trusted|scal\w+))|"
    r"\b(worldwide|global|globally|nigeria|africa)\b\W{0,4}(fully )?(remote|candidates|applicants)\b")
NOT_HIRING = re.compile(r"\b(customers?|clients?|users?|compan(y|ies)|business(es)?|offices?|partners?|markets?|brands?|"
                        r"merchants?|operations?|employees|staff|teams?|people served|communities)\b")
OPEN_PLACE = re.compile(r"\b(worldwide|anywhere|global|globally|nigeria|lagos|abuja|africa|all countries|any country)\b")
NEEDS_LANGUAGE = re.compile(
    r"\b(fluen\w+|native|professional proficiency|proficien\w+)\b[^.\n]{0,25}\b(korean|japanese|chinese|mandarin|hindi|arabic|"
    r"hebrew|turkish|russian|german|dutch|swedish|norwegian|danish|italian|spanish|portuguese|french|polish)\b[^.\n]*|"
    r"\b((chinese|mandarin) (and|&) english|english (and|&) (chinese|mandarin))\b[^.\n]*")


OPENS_WIDER = re.compile(r"\b(nigerians?|nigeria|africans?|africa|worldwide|anywhere in the world)\b")
NAIRA_PAY = re.compile(r"\b(salary|pay|compensation)\b\W{0,6}(ngn|n)\s?\d[\d,]{5,}\b")


def limits(low):
    """The first wording that shuts Nigeria out. 'LATAM, Africa and Eastern Europe' does not."""
    for m in [*LIMIT.finditer(low), *NEGATIVE.finditer(low)]:
        a = max(low.rfind("\n", 0, m.start()), low.rfind(". ", 0, m.start())) + 1
        b = min(x for x in (low.find("\n", m.end()), low.find(". ", m.end()), len(low)) if x >= 0)
        said = re.sub(r"\b(south|north) africa\b", "", low[a:b])
        if re.search(r"(exclud|except|not )[^.]{0,80}nigeria", said) or not OPENS_WIDER.search(said) \
                and not re.search(r"\bif\b", low[max(0, m.start() - 25):m.end()]):
            return clean(m.group(0))[:80]
    return ""


HYBRID = re.compile(r"\bthis is an? \W*hybrid\b|\b(location|workplace) ?type\W+hybrid\b|\bhybrid working:|\bfull-time, hybrid\b|"
                    r"(?m:^\W*[a-z ,]{3,40} - hybrid\W*$)")


def world_place(place):
    """A location that names Nigeria, Africa or the world, South Africa not counted."""
    return bool(OPEN_PLACE.search(fold(place).replace("south africa", "")))


def other_place(place):
    return bool(re.search(r"\b(" + OTHER_COUNTRIES + r")\b", fold(place)))


_PAGES = {}
_PAGE_ERR = []
_SCRAPES = [0]
SCRAPE_CAP = 250  # Firecrawl reads per run; roles past it wait for the next run


def read_page(url, scrape=True):
    """A job page as {title, text, url}, or None. Read directly first; when the direct read is
    refused or shows no text (pages built by script), through Firecrawl if its key exists."""
    if "micro1.ai" in url:
        url = re.sub(r"\?.*", "", url)
    got = _PAGES.get(url)
    if got is None:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": BROWSER_UA, "Accept": "text/html"})
            with urllib.request.urlopen(req, timeout=25) as r:
                raw, final = r.read(1_500_000).decode("utf-8", "replace"), r.geturl()
            if "ashbyhq.com" in url:  # the advert sits in the page's own data script
                raw = re.sub(r"</?script[^>]*>", "\n", raw)
                for a, b in (("\\u003c", "<"), ("\\u003e", ">"), ("\\u0026", "&"), ("\\n", "\n"), ('","', "\n")):
                    raw = raw.replace(a, b)
            m = re.search(r"(?is)<title[^>]*>(.*?)</title>", raw)
            got = {"title": html_text(m.group(1)) if m else "", "text": html_text(raw), "url": final}
            if domain(url).endswith(BOARD_HOSTS):
                got["advert"] = advert_only(raw)
        except Exception:
            got = {"title": "", "text": "", "url": url}
        got["scraped"] = False
        _PAGES[url] = got
    if scrape and not got["scraped"] and len(got["text"]) < 1500:
        got = scrape_page(url) or got
        _PAGES[url] = got
    return got if got["text"] else None


def scrape_page(url):
    key = os.environ.get("FIRECRAWL_API_KEY", "").strip()
    if not key:
        _PAGE_ERR.append("no FIRECRAWL_API_KEY in this run, and the page refused the direct read")
        return None
    if _SCRAPES[0] >= SCRAPE_CAP:
        return None
    _SCRAPES[0] += 1
    for attempt in (1, 2):
        # Firecrawl's plan allows about 10 requests a minute: pace them, retry a 429 once
        time.sleep(6.5 if attempt == 1 else 40)
        try:
            req = urllib.request.Request(
                "https://api.firecrawl.dev/v2/scrape",
                data=json.dumps({"url": url, "formats": ["markdown"], "maxAge": 0}).encode(),
                headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=90) as r:
                d = json.loads(r.read().decode("utf-8", "replace")).get("data") or {}
            m = d.get("metadata") or {}
            return {"title": clean(m.get("title")), "text": html.unescape(d.get("markdown") or ""),
                    "url": m.get("url") or url, "scraped": True}
        except urllib.error.HTTPError as e:
            if e.code != 429 or attempt == 2:
                body = e.read(200).decode("utf-8", "replace")  # never contains the key
                _PAGE_ERR.append(f"HTTP {e.code} {body}"[:240])
                return None
        except Exception as e:
            _PAGE_ERR.append(f"{type(e).__name__}: {e}"[:240])
            return None


def went_home(url, final):
    """A closed job often sends the reader to the site's front page or job list."""
    a, b = urllib.parse.urlsplit(url), urllib.parse.urlsplit(final)
    a, b = a.path.rstrip("/"), b.path.rstrip("/")
    return a != b and a.startswith(b + "/")


def names_job(title, page):
    """Does this page carry this job's title? Short titles must be in the page's heading area."""
    norm = lambda s: " " + re.sub(r"[^a-z0-9]+", " ", fold(s)).strip() + " "
    head, text = norm(page["title"] + " " + page["text"][:1500]), norm(page["text"])
    parts = [title, re.split(r"\s[-–—|]\s|\(|:|\[", title)[0]]
    for t in (norm(p) for p in parts):
        if t.strip() and (t in head or len(t.split()) >= 3 and t in text):
            return True
    return False


def rules_on_title(title):
    t = EITHER_ENGLISH.sub("english", fold(title))
    if re.search(r"\b(" + OTHER_COUNTRIES + r")\b", t) and not re.search(r"nigeria|\bafrica\b|worldwide|global", t.replace("south africa", "")):
        return "title names another country or region"
    if re.search(FOREIGN_LANGUAGE.pattern + r"|\bbilingual\b", t) and not re.search(r"yoruba|igbo|hausa|pidgin", t):
        return "needs another language"
    if re.search(r"\b(veterans?|cleared)\b", t):
        return "for another country's veterans or cleared staff"
    return ""


def rules_on_page(j, page):
    """(True, place) when the page opens the role to Nigeria, else (False, why)."""
    title, text = j["title"], page["text"]
    micro1 = (j.get("company") or "").lower() == "micro1"
    if j.get("source", "").startswith("We Work Remotely") or "weworkremotely" in j["apply"]:
        text = re.sub(r"(?i)anywhere in the world", " ", text)  # that site's label, not the employer's words
    if not_english(title, text[:6000]):
        return False, "advert is not in English"
    # The form after the advert (US veteran and disability questions) is not the job's own limit,
    # and "RemoteNigeriaFull-time" is three labels whose spacing was lost.
    text = re.split(r"(?i)voluntary self-identification|pursuant to VEVRAA", text)[0]
    text = re.sub(r"(?<=[a-z])(?=[A-Z][a-z])", " ", re.sub(r"[*_]{2,}", " ", text))
    low = MICRO1_PREFERS.sub("", fold(text))
    for m in NEEDS_LANGUAGE.finditer(EITHER_ENGLISH.sub("english", low)):
        if not re.search(r"plus|bonus|nice|prefer|advantage|asset|desir|or english|optional", m.group(0)):
            return False, "needs another language"
    if limits(low):
        return False, "limited to another country: " + limits(low)
    for m in re.finditer(r"\bremote ?\(([^()\n]{2,60})\)", low[:3000]):  # "Remote (Europe)" beside the title
        if other_place(m.group(1)) and not world_place(m.group(1)) and not re.search(r"hour|time|overlap|shift", m.group(1)):
            return False, "limited to another country: " + m.group(0)
    places = [clean(x) for x in re.findall(r"(?im)^\W*locations?\W*[:\n]\W*(.{3,200})$", text[:12000])]
    for p in places if micro1 else []:
        if other_place(p) and not world_place(p):
            return False, "limited to another country: " + p[:80]
    # The employer's own board gave us the location (company boards, not aggregators or sheets).
    region = j["region"]
    if j.get("origin") == "feed" and j.get("source") not in AGGREGATORS and not micro1:
        first = region.split(" / ")[0]
        if j.get("source") == "Greenhouse" and other_place(first) and not re.search(r"worldwide|anywhere|nigeria|\bafrica\b", fold(first).replace("south africa", "")):
            return False, "limited to another country: " + first[:80]
        if world_place(region):
            return True, region
    for p in places:
        if world_place(p) and not NOT_HIRING.search(fold(p)):
            return True, p if len(p) <= 60 else region
    for m in REACH.finditer(low.replace("south africa", "")):
        if not NOT_HIRING.search(m.group(0)):
            return True, "Worldwide" if micro1 else region
    if not micro1:  # a short line near the top of the advert, such as "Remote, Nigeria"
        for line in low.replace("south africa", "")[:3000].split("\n"):
            if line.strip(" #-*") in ("global", "worldwide", "nigeria", "africa"):
                return True, region
            if len(line) <= 80 and OPEN_PLACE.search(line) and re.search(r"remote|locat|based", line) and not NOT_HIRING.search(line):
                return True, region
        if NAIRA_PAY.search(low):  # an advert paid in naira is a Nigerian one
            return True, region
    return False, "page does not say Nigeria, Africa or worldwide"


def confirm_role(j, cfg):
    """(True, place), (False, why) or (None, why) when the page could not be read."""
    posted, added = j.get("posted"), dt.date.fromisoformat(j["added"])
    if not posted:
        return False, "no posting date"
    if dt.date.fromisoformat(posted) > added + dt.timedelta(days=1):
        return False, "posting date is in the future"
    if (added - dt.date.fromisoformat(posted)).days > cfg["feed_max_age_days"]:
        return False, f"posted more than {cfg['feed_max_age_days']} days before it reached us"
    why = rules_on_title(j["title"])
    if why:
        return False, why
    if not j["apply"].startswith("http"):
        return False, "no job page to confirm"
    page = read_page(j["apply"])
    if page and went_home(j["apply"], page["url"]):
        return False, "employer page closed"
    if page and not page["scraped"] and (not names_job(j["title"], page) or not_english(j["title"], page["text"][:6000])):
        page["text"] = page["text"][:1400]  # a page built by script: read it once more, rendered
        page = read_page(j["apply"])
    if not page or not page["scraped"] and not names_job(j["title"], page):
        return None, "page could not be read"
    if not names_job(j["title"], page):
        return False, "apply link does not open this job"
    if CLOSED_TEXT.search(page["text"]):
        return False, "employer page closed"
    region = j["region"]
    if domain(j["apply"]).endswith(BOARD_HOSTS):  # from here on only the employer's words count
        if not page.get("advert"):
            return None, "page could not be read"
        page, region = {**page, "text": page["advert"]}, ""
    if office_role(region, j["title"], page["text"]) or HYBRID.search(fold(page["text"])):
        return False, "office role in one place, not remote"
    return rules_on_page(j, page)


def cmd_confirm(cfg, log):
    """Pass every role not yet confirmed through the gate. Unreadable ones wait in
    listings.json under 'pending', off the board, and are dropped once they are no longer fresh."""
    live = load(F_LIVE, {"listings": []})
    archive = load(F_ARCHIVE, {"listings": []})
    t0 = today()
    for j in live.get("pending", []):
        j["added"] = t0.isoformat()  # it goes up today, so its age is counted to today
    todo = [j for j in live["listings"] if not j.get("confirmed")] + live.get("pending", [])
    keep, pending, n = [j for j in live["listings"] if j.get("confirmed")], [], {True: 0, False: 0, None: 0}
    with ThreadPoolExecutor(max_workers=6) as ex:  # direct reads together; Firecrawl reads stay one at a time
        list(ex.map(lambda j: read_page(j["apply"], scrape=False) if j["apply"].startswith("http") else None, todo))
    for j in todo:
        ok, why = confirm_role(j, cfg)
        n[ok] += 1
        if ok:
            j["confirmed"], j["checked"] = t0.isoformat(), t0.isoformat()
            j.pop("m1_ok", None)
            if j["region"] != why or (j.get("company") or "").lower() == "micro1":
                j["region"] = scrub(why)
                j["why"] = why_line(j)
            keep.append(j)
        elif ok is None:
            pending.append(j)
        else:
            j["closed"], j["closed_reason"] = t0.isoformat(), why
            archive["listings"].append(j)
            log["closed"].append(f"{j['title']} — {j['company']} ({why})")
    live["listings"], live["pending"] = keep, pending
    save(F_LIVE, live)
    save(F_ARCHIVE, archive)
    if _PAGE_ERR:
        print(f"confirm: {len(_PAGE_ERR)} page read(s) failed; first reason: {_PAGE_ERR[0]}")
    print(f"confirm: {len(todo)} read, {n[True]} confirmed, {n[False]} turned away, {n[None]} waiting; "
          f"{_SCRAPES[0]} Firecrawl reads")


def selftest():
    """The seven rules on the wordings that once slipped through (python3 jobboard.py selftest)."""
    def says(title, text, company="micro1", **kw):
        j = {"title": title, "company": company, "region": "Remote", "apply": "https://x.test/1", "source": "", **kw}
        why = rules_on_title(title)
        return False if why else rules_on_page(j, {"title": title, "text": title + "\n" + text})[0]
    for place in ("Remote, US-based only", "Remote (Mexico)", "Remote (U.S.)", "United States, Remote", "U.S based", "Remote",
                  "Remote - Based in United States or Canada", "Remote - based in Alabama, Alaska", "Remote (India, Brazil-based)"):
        assert not says("Data Expert", f"**Location:** {place}"), place
    for place in ("Global, fully remote", "Remote (Globally)", "Remote, worldwide", "Remote, Nigeria"):
        assert says("Data Expert", f"**Location:** {place}"), place
    for title in ("Enfermero/a (México)", "At-Home Video Recorder (U.S)", "Expert – French Speaking", "Greek: Wolof", "Veterans Program"):
        assert not says(title, "**Location:** Global, fully remote"), title
    assert not says("Tax Expert", "Location: Global\nLicensed attorney admitted to practice law in the US (any state)")
    assert not says("Product Lead", "We serve 100 million customers worldwide. Work with clients worldwide.", "Acme")
    assert says("Product Lead", "We hire from anywhere in the world.", "Acme")
    assert location_ok("Remote", "This role is open to candidates globally.")[0]
    assert not location_ok("Remote", "We serve clients globally. Based in South Africa.")[0]
    assert says("Recorder | English or Spanish", "Fluent English or Spanish. We hire from anywhere in the world.", "Acme")
    assert not says("Recorder", "Fluent English or French and fluent Spanish. We hire from anywhere in the world.", "Acme")
    assert not says("Product Lead", "Work from anywhere in the US.", "Acme")
    assert not says("Product Lead", "Anywhere in the World\nWork with us.", "Acme", source="We Work Remotely")
    assert says("Recruiter", "This role is open to candidates based in LATAM, Africa, and Eastern Europe.\nHiring in Africa.", "Acme")
    assert not says("Accountant", "Worldwide\nYou must be currently based in Latin America (LATAM) or Europe.", "Acme")
    assert not says("ML Engineer", "Working in a globally distributed team.\nThis role will be remote, and based in India - Karnataka.", "Acme")
    assert not says("Talent Manager", "Experience recruiting within a globally distributed organization.", "Acme")
    assert says("Planner", "Remote, Global\nVoluntary Self-Identification\na veteran of the U.S. military", "Acme")
    assert says("Sales Head", "**Remote**NigeriaBusiness DevelopmentFull-time", "Acme")
    assert says("IT Support", "Salary N400,000 - N600,000\nThis is a remote position.", "Acme")
    assert says("Editor", "Pay\n₦120,000 to ₦150,000\nRemote", "Acme")
    assert not says("Growth Intern", "Remote, worldwide\nStrong Chinese and English reading skills", "Acme")
    ad = json.dumps({"@type": "JobPosting", "title": "X", "datePosted": today().isoformat(), "description": "<p>Based in APAC</p>"})
    assert advert_only(f'<a>Remote Jobs in Nigeria</a><script type="application/ld+json">{ad}</script>') == "Based in APAC"
    assert HYBRID.search(fold("This is a **hybrid role**, working from our office in Lagos")) and not HYBRID.search("hybrid or fully remote work")
    assert HYBRID.search(fold("Junior Account Lead\n\nLondon - Hybrid\n\nAbout us"))
    assert says("Engineer", "Salary N1,000,000 - N1,200,000\nThis is a remote position.", "Acme")
    assert not says("Analyst", "Location: Remote (Middle East & Africa)\nRemote Global - Middle East and North Africa", "Acme")
    assert not says("Bilingual Virtual Assistant", "Worldwide", "Acme")
    assert not says("Full-Stack Engineer", "Remote (Europe) · Full-time\nProducts used worldwide.", "Acme", region="Global", origin="feed")
    assert says("Data Analyst", "Remote (must accommodate US working hours)", "Acme", region="Worldwide", origin="feed")
    assert says("Full-Stack Engineer", "Remote (Europe, Africa) · Full-time", "Acme", region="Global", origin="feed")
    assert office_role("Country of Operations / Kenya / Nigeria / Rwanda", "Government Relations Specialist", "Countries: Kenya, Nigeria")
    assert not office_role("Kenya / Nigeria / Rwanda / Ghana", "Data Lead", "This is a remote role")
    age = lambda days: confirm_role({"title": "X", "company": "Acme", "apply": "x", "added": today().isoformat(),
                                     "posted": days is not None and (today() - dt.timedelta(days=days)).isoformat()}, {"feed_max_age_days": 7})[1]
    assert "7 days" in age(8) and "7 days" not in age(7) and age(None) == "no posting date" and "future" in age(-3)
    assert expiry({"posted": "2026-12-01", "added": "2026-12-05"}, {"max_age_days": 30}) == dt.date(2026, 12, 31)
    assert not names_job("Engineering Manager", {"title": "Toptal - Enterprise Sales Development Representative", "text": "Canada"})
    assert went_home("https://a.co/remote-jobs/x-1", "https://a.co/") and not went_home("https://a.co/x", "https://a.co/x/")
    print("selftest: all rules hold")


def cmd_expire(cfg, log):
    live = load(F_LIVE, {"listings": []})
    archive = load(F_ARCHIVE, {"listings": []})
    t0 = today()
    keep = []
    for j in live["listings"]:
        if not region_names_nigeria_or_africa(j):
            j["closed"] = t0.isoformat()
            j["closed_reason"] = "region does not confirm Nigeria or Africa"
            archive["listings"].append(j)
            log.setdefault("not_eligible", []).append(f"{j['title']} — {j['company']}")
            print(f"expire: taken off (not confirmed for Nigeria/Africa): {j['title']} — {j['company']}")
        elif expiry(j, cfg) < t0:
            j["closed"] = t0.isoformat()
            j["closed_reason"] = "deadline passed" if j.get("deadline") else "older than the board's age limit"
            archive["listings"].append(j)
            log["expired"].append(f"{j['title']} — {j['company']}")
        else:
            keep.append(j)
    live["listings"] = keep
    # Archive only needs ids long enough to stop feeds re-adding a closed role.
    cutoff = (t0 - dt.timedelta(days=120)).isoformat()
    archive["listings"] = [a for a in archive["listings"] if (a.get("closed") or "") >= cutoff]
    save(F_LIVE, live)
    save(F_ARCHIVE, archive)
    print(f"expire: {len(log['expired'])} came off; {len(keep)} live")


def cmd_remove(arg):
    live = load(F_LIVE, {"listings": []})
    archive = load(F_ARCHIVE, {"listings": []})
    n = norm_url(arg)
    hit = [j for j in live["listings"] if j["id"] == arg or norm_url(j["apply"]) == n]
    if not hit:
        sys.exit(f"remove: no live listing matches {arg}")
    for j in hit:
        j["closed"] = today().isoformat()
        j["closed_reason"] = "removed by hand"
        archive["listings"].append(j)
    live["listings"] = [j for j in live["listings"] if j not in hit]
    save(F_LIVE, live)
    save(F_ARCHIVE, archive)
    print(f"remove: took down {len(hit)} listing(s)")


# ─────────────────────────────────────────────────────────────── render

def e(s):
    return html.escape(str(s), quote=True)


FAMILY_ICON = {
    "Virtual Assistant & Admin": "🗂️", "Executive & Personal Assistant": "📅", "Customer Service & Success": "🎧",
    "Community Management": "💬", "Executive & Operations": "⚙️", "Legal": "⚖️", "Sales & Accounts": "📈",
    "Marketing & Creative": "🎨", "Finance & Accounting": "🧾", "Data & Product": "📊", "Tutoring & Teaching": "🎓",
    "Tech & IT": "💻", "Volunteer & Internship": "🌱",
}
SHARE_ICON = ('<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" '
              'stroke-linecap="round" stroke-linejoin="round"><circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/>'
              '<circle cx="18" cy="19" r="3"/><path d="m8.6 13.5 6.8 4M15.4 6.5l-6.8 4"/></svg>')


def card(j, cfg, page=False):
    pd_ = dt.date.fromisoformat(j["posted"]) if j.get("posted") else None
    ld = dt.date.fromisoformat(board_date(j))
    when = ("Posted " if pd_ else "Listed ") + f"{ld.day} {ld.strftime('%b')}"
    dl = ""
    if j.get("deadline"):
        d = dt.date.fromisoformat(j["deadline"])
        dl = f'<span class="jb-dl" data-closes="{d.isoformat()}">Closes {d.day} {d.strftime("%b")}</span>'
    link = j["apply"]
    href = link if link.startswith("http") else ("mailto:" + link if "@" in link else link)
    bullets = "".join(f"<li>{e(b)}</li>" for b in j["bullets"])
    src = e(re.sub(r"\s*\(link you sent\)", "", j.get("source") or ""))
    chk = dt.date.fromisoformat(j["checked"]) if j.get("checked") else None
    chk_txt = f" · Link checked {chk.day} {chk.strftime('%b')}" if chk else ""
    if page:
        # the job page: the free CV check sits beside Apply, never in front of it; no
        # "checked" date, so a live page is rewritten only when the role itself changes
        extra, chk_txt = JP_ASK, ""
    else:
        extra = (f'<button class="jb-share" type="button" data-share="{j["id"]}" aria-haspopup="dialog" hidden>{SHARE_ICON}<span>Share job</span></button>\n'
                 '<a class="jb-ask" href="../masterclass/">Unsure you qualify? Join the free Launchpad</a>')
    return f'''<article class="jb-card" id="job-{j["id"]}" data-id="{j["id"]}" data-family="{e(j["family"])}" data-date="{ld.isoformat()}" data-added="{j["added"]}" data-q="{e((j["title"] + " " + j["company"] + " " + j["family"] + " " + " ".join(j["bullets"])).lower())}">
<header class="jb-head"><span class="jb-fam"><i aria-hidden="true">{FAMILY_ICON.get(j["family"], "💼")}</i>{e(j["family"])}</span><span class="jb-when"><time datetime="{ld.isoformat()}">{when}</time>{dl}</span></header>
<h3 class="jb-title"><span class="jb-e" aria-hidden="true">👨🏽‍💻</span>{e(j["title"])}</h3>
<dl class="jb-meta">
<div><dt><span aria-hidden="true">🏢</span> Company</dt><dd>{e(j["company"])}</dd></div>
<div><dt><span aria-hidden="true">🌍</span> Remote Region</dt><dd>{e(j["region"])}</dd></div>
<div><dt><span aria-hidden="true">🇳🇬</span> Nigeria Eligible</dt><dd class="jb-yes">YES</dd></div>
<div><dt><span aria-hidden="true">⏰</span> Job Type</dt><dd>{e(j["type"])}</dd></div>
<div><dt><span aria-hidden="true">💼</span> Experience</dt><dd>{e(j["experience"])}</dd></div>
<div><dt><span aria-hidden="true">💰</span> Salary</dt><dd>{e(j["salary"])}</dd></div>
</dl>
<h4 class="jb-h"><span aria-hidden="true">📌</span> What they&#8217;re looking for</h4>
<ul class="jb-list">{bullets}</ul>
<div class="jb-why"><b>Why it made the board</b><p>{e(j["why"])}</p></div>
<div class="jb-actions">
<a class="jb-apply" href="{e(href)}" target="_blank" rel="noopener nofollow"><span>Apply here</span><span class="jb-arrow" aria-hidden="true">→</span></a>
{extra}
</div>
<p class="jb-src">Source: {src}{chk_txt}</p>
</article>'''



# ─────────────────────────────────────────── job board teaser on other pages
# A short advert for the board on the main pages, between
# <!--JOBTEASE:START ctx=...--> and <!--JOBTEASE:END-->. It leads with fields
# (not individual jobs) and with readiness: seeing roles is supply, being hired
# for them is capacity. Rewritten on every board run so the counts stay live.
TEASE_PAGES = ["index.html", "testimonials.html", "masterclass/index.html"]
TEASE_COPY = {
    "home": ("{n} remote roles open to Nigeria, live right now.", "Are you ready for them?",
             "Every role is checked twice a day and taken down when it closes. Start with your field.",
             ("Open the job board", "jobs/"), ("Get ready for these roles", "foundationtraining/")),
    "stories": ("The roles in these stories are still being posted.", "{n} are live today.",
                "Same board, same rule: every role is open to someone living in Nigeria. Pick your field.",
                ("Open the job board", "jobs/"), ("Get ready for these roles", "foundationtraining/")),
    "register": ("Not sure what you are getting ready for?", "See the {n} roles live today.",
                 "Pick your field and read three adverts. Then choose the door that closes the gap between you and them.",
                 ("Open the job board", "jobs/"), ("Find what is holding you back", "diagnose/")),
    "foundation": ("This is what you are training for:", "{n} live roles open to Nigeria.",
                   "The roles are already there. The twenty days are about being the person they hire. Pick your field and look.",
                   ("See the roles by field", "jobs/"), ("Enrol in Foundation Training", "#pricing")),
}
TEASE_CSS = """<style>
.jt{--jt-o:#FF5722;--jt-line:rgba(255,255,255,.12);--jt-card:rgba(255,255,255,.035);--jt-mut:rgba(255,255,255,.66);position:relative;overflow:hidden;border:1px solid var(--jt-line);border-radius:22px;padding:clamp(1.3rem,3.4vw,2.2rem);margin:clamp(1.8rem,4vw,2.6rem) 0;background:radial-gradient(120% 140% at 100% 0,rgba(255,87,34,.14),transparent 55%),var(--jt-card);text-align:left;}
html[data-theme="day"] .jt{--jt-o:#E8470F;--jt-line:rgba(20,17,14,.12);--jt-card:#fff;--jt-mut:#52514C;}
.jt-k{display:inline-flex;align-items:center;gap:.5rem;font:700 .64rem/1 'Inter',system-ui,sans-serif;letter-spacing:.16em;text-transform:uppercase;color:var(--jt-o);margin:0 0 .9rem;}
.jt-k i{width:8px;height:8px;border-radius:50%;background:#25D366;animation:jtPing 2s infinite;}
@keyframes jtPing{0%{box-shadow:0 0 0 0 rgba(37,211,102,.55)}70%{box-shadow:0 0 0 9px rgba(37,211,102,0)}100%{box-shadow:0 0 0 0 rgba(37,211,102,0)}}
.jt h2{font-family:'Space Grotesk',system-ui,sans-serif;font-size:clamp(1.45rem,3.6vw,2.2rem);font-weight:800;letter-spacing:-.02em;line-height:1.15;margin:0 0 .6rem;}
.jt h2 em{font-style:normal;color:var(--jt-o);display:block;}
.jt-p{color:var(--jt-mut);font-size:.95rem;line-height:1.6;margin:0 0 1.2rem;max-width:56ch;}
.jt-fs{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:.55rem;margin:0 0 1.3rem;}
@media(max-width:860px){.jt-fs{grid-template-columns:repeat(2,minmax(0,1fr));}}
.jt-f{display:grid;grid-template-columns:auto 1fr;grid-template-areas:"i n" "i c";column-gap:.6rem;align-items:center;padding:.75rem .85rem;border:1px solid var(--jt-line);border-radius:14px;text-decoration:none;color:inherit;background:var(--jt-card);transition:transform .25s,border-color .25s;}
.jt-f:hover{transform:translateY(-2px);border-color:var(--jt-o);}
.jt-f i{grid-area:i;font-style:normal;font-size:1.35rem;}
.jt-f b{grid-area:n;font-size:.86rem;line-height:1.25;font-weight:700;}
.jt-f span{grid-area:c;font-size:.74rem;color:var(--jt-mut);}
.jt-f span em{font-style:normal;color:#25D366;font-weight:700;}
.jt-ready{display:flex;gap:.8rem;align-items:flex-start;padding:.9rem 1rem;border-radius:14px;border:1px dashed var(--jt-line);margin:0 0 1.2rem;font-size:.9rem;line-height:1.55;}
.jt-ready b{color:var(--jt-o);}
.jt-ready a{color:inherit;font-weight:700;text-decoration:underline;text-decoration-color:var(--jt-o);text-underline-offset:3px;}
.jt-cta{display:flex;flex-wrap:wrap;gap:.6rem;}
.jt-cta a{display:inline-flex;align-items:center;gap:.45rem;padding:.85rem 1.25rem;border-radius:100px;font-weight:700;font-size:.95rem;text-decoration:none;border:1px solid var(--jt-line);color:inherit;transition:transform .25s;}
.jt-cta a:first-child{background:var(--jt-o);border-color:var(--jt-o);color:#fff;}
.jt-cta a:hover{transform:translateY(-2px);}
@media(max-width:560px){.jt-f{grid-template-columns:1fr;grid-template-areas:"i" "n" "c";row-gap:.25rem;padding:.8rem;}.jt-f i{font-size:1.25rem;}.jt-cta a{flex:1 1 100%;justify-content:center;}}
@media(prefers-reduced-motion:reduce){.jt-k i{animation:none;}.jt-f,.jt-cta a{transition:none;}}
</style>"""


def teaser_html(live, ctx, base):
    if ctx == "launch":
        # the Launchpad page's "no role yet?" card: one live line
        n = len(live)
        return (f'<!--JOBTEASE:START ctx=launch-->\n'
                f'<p class="lp-live"><i aria-hidden="true"></i><span><b>{n}</b> remote role{"s" if n != 1 else ""} open to people in Nigeria '
                f'{"are" if n != 1 else "is"} live on the job board right now.</span></p>\n<!--JOBTEASE:END-->')
    if ctx == "globe":
        # the home page's world section: one live line; the section carries its own buttons
        n = len(live)
        return (f'<!--JOBTEASE:START ctx=globe-->\n'
                f'<p class="gl-live"><i aria-hidden="true"></i><span><b>{n}</b> remote role{"s" if n != 1 else ""} open to people in Nigeria '
                f'are live on the board right now, each one checked twice a day.</span></p>\n<!--JOBTEASE:END-->')
    t0 = today()
    week = (t0 - dt.timedelta(days=7)).isoformat()  # "new" as on the board: posted in the last 7 days
    counts, new = {}, {}
    for j in live:
        counts[j["family"]] = counts.get(j["family"], 0) + 1
        if board_date(j) >= week:
            new[j["family"]] = new.get(j["family"], 0) + 1
    top = sorted(counts, key=lambda f: -counts[f])[:8]
    n = len(live)
    h1, h2, lede, a1, a2 = TEASE_COPY[ctx]
    href = lambda h: h if h.startswith("#") else base + h
    tiles = "".join(
        f'<a class="jt-f" href="{base}jobs/?field={urllib.parse.quote(f)}#board"><i aria-hidden="true">{FAMILY_ICON.get(f, "💼")}</i>'
        f'<b>{e(f)}</b><span>{counts[f]} role{"s" if counts[f] != 1 else ""}'
        + (f' · <em>{new[f]} new</em>' if new.get(f) else "") + '</span></a>' for f in top)
    return (f'<!--JOBTEASE:START ctx={ctx}-->\n{TEASE_CSS}\n'
            f'<aside class="jt" aria-labelledby="jt-{ctx}">\n'
            f'<p class="jt-k"><i aria-hidden="true"></i>Live &middot; Remote Job Board</p>\n'
            f'<h2 id="jt-{ctx}">{e(h1.format(n=n))} <em>{e(h2.format(n=n))}</em></h2>\n'
            f'<p class="jt-p">{e(lede)}</p>\n<div class="jt-fs">{tiles}</div>\n'
            f'<p class="jt-ready"><span aria-hidden="true">💡</span><span>Seeing the roles is <b>supply</b>. Being the person they hire is <b>capacity</b>: '
            f'if you cannot yet show you can do the work, <a href="{base}foundationtraining/">Foundation Training</a> builds it, '
            f'and <a href="{base}capacityscan/">the free Capacity Audit</a> tells you where you stand.</span></p>\n'
            f'<div class="jt-cta"><a href="{href(a1[1])}">{e(a1[0])} &rarr;</a><a href="{href(a2[1])}">{e(a2[0])} &rarr;</a></div>\n'
            f'</aside>\n<!--JOBTEASE:END-->')


def update_teasers(live):
    for rel in TEASE_PAGES:
        path = os.path.join(ROOT, rel)
        if not os.path.exists(path):
            continue
        base = "../" * rel.count("/")
        with open(path, encoding="utf-8") as f:
            page = f.read()
        out = re.sub(r"<!--JOBTEASE:START ctx=(\w+)-->.*?<!--JOBTEASE:END-->",
                     lambda m: teaser_html(live, m.group(1), base), page, flags=re.S)
        if out != page:
            with open(path, "w", encoding="utf-8") as f:
                f.write(out)


def render(cfg):
    live = load(F_LIVE, {"listings": []})["listings"]
    t0 = today()
    live = [j for j in live if expiry(j, cfg) >= t0]
    # Roles posted in the last 7 days first, newest on the site at the top; the rest,
    # still open, follow. The page's script draws the headings from the same rule.
    week = (t0 - dt.timedelta(days=7)).isoformat()
    key = lambda j: (board_date(j) >= week, j.get("added", ""), board_date(j))
    live.sort(key=key, reverse=True)
    cards = "\n".join(card(j, cfg) for j in live)
    payload = {j["id"]: {"t": copy_text(j), "title": j["title"], "company": j["company"]} for j in live}
    fams = [f for f in FAMILIES if any(j["family"] == f for j in live)]
    counts = {f: sum(1 for j in live if j["family"] == f) for f in fams}
    empty = '<p class="jb-empty">No live roles right now. New ones are added twice a day.</p>' if not live else ""
    data = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    tiles = "".join(
        f'<button class="jb-cat" type="button" data-fam="{e(f)}"><span class="jb-cat-i" aria-hidden="true">{FAMILY_ICON.get(f, "💼")}</span>'
        f'<b>{e(f)}</b><span class="jb-cat-n">{counts[f]} role{"s" if counts[f] != 1 else ""}</span>'
        f'<span class="jb-cat-new" data-new-for="{e(f)}"></span></button>' for f in sorted(fams, key=lambda f: -counts[f]))
    block = (
        "<!--JOBS:START (generated by jobboard.py — edit jobs/data, not this block)-->\n"
        f'<div class="jb-cats" id="jbCats" role="group" aria-label="Browse by field">{tiles}</div>\n'
        f'<div class="jb-grid" id="jbGrid">\n{cards}\n</div>\n{empty}\n'
        f'<script type="application/json" id="jbData">{data}</script>\n'
        "<!--JOBS:END-->")
    with open(PAGE, encoding="utf-8") as f:
        page = f.read()
    out = re.sub(r"<!--JOBS:START.*?<!--JOBS:END-->", lambda m: block, page, flags=re.S)
    out = re.sub(r'(<b id="jbCount"[^>]*>)[^<]*(</b>)', rf"\g<1>{len(live)}\g<2>", out)
    week = (today() - dt.timedelta(days=7)).isoformat()
    out = re.sub(r'(<b id="jbNewCount"[^>]*>)[^<]*(</b>)', rf"\g<1>{sum((j.get('posted') or '') >= week for j in live)}\g<2>", out)
    out = re.sub(r'(<b id="jbFields"[^>]*>)[^<]*(</b>)', rf"\g<1>{len(fams)}\g<2>", out)
    out = re.sub(r'(<time id="jbUpdated" datetime=")[^"]*(">)[^<]*(</time>)',
                 rf"\g<1>{t0.isoformat()}\g<2>{fmt_date(t0)}\g<3>", out)
    return page, out, len(live)


def touch_sitemap():
    """Tell search engines the board changed today."""
    p = os.path.join(ROOT, "sitemap.xml")
    try:
        s = open(p, encoding="utf-8").read()
    except FileNotFoundError:
        return
    out = re.sub(r"(<loc>https://everythingremotejob\.com/jobs/</loc><lastmod>)[^<]*(</lastmod>)",
                 rf"\g<1>{today().isoformat()}\g<2>", s)
    if out != s:
        open(p, "w", encoding="utf-8").write(out)


F_ALERT = os.path.join(DATA, "latest.json")


def write_alert_feed(live):
    """The small feed the service worker reads to tell an installed app about new
    roles (see sw.js, erj-alerts.js). Every live id, plus the roles added in the
    last two days by name. Rewritten only when the board itself changes."""
    t0 = today()
    recent = {t0.isoformat(), (t0 - dt.timedelta(days=1)).isoformat()}
    fresh = sorted((j for j in live if j.get("added") in recent), key=lambda j: j.get("added", ""), reverse=True)
    feed = {"live": len(live), "ids": sorted(j["id"] for j in live),
            "new": [{"id": j["id"], "title": j["title"], "company": j["company"]} for j in fresh[:60]]}
    old = load(F_ALERT, None)
    if old and {k: old.get(k) for k in feed} == feed:
        return
    feed["updated"] = dt.datetime.now(WAT).isoformat(timespec="minutes")
    with open(F_ALERT, "w", encoding="utf-8") as f:
        json.dump(feed, f, ensure_ascii=False, separators=(",", ":"))


# ─────────────────────────────────────────────────────────── job pages
# One page per role at /jobs/<id>/, so a shared link previews that role (its own
# title in WhatsApp) and never dies: when the role comes down, the same URL says
# it has closed and lists similar live roles. The chrome (head, menu, footer,
# scripts) is lifted from jobs/index.html on every build, so a version bump there
# reaches every job page. The card styles go to jobs/job.css, one cached file.
SITE = "https://everythingremotejob.com"
JP_ASK = ('<a class="jb-ask jp-cv" href="../../cvscan/?utm_source=job_page&amp;utm_medium=referral&amp;utm_campaign=job_share">'
          'Free CV check: is your CV ready for this role?</a>')
JP_CSS = """
.jp-hero{padding:clamp(1.4rem,4vw,2.6rem) 0 .4rem;}
.jp-back a{color:var(--ink-soft,inherit);font-weight:600;text-decoration:none;}
.jp-back a:hover{color:var(--accent,#FF5722);}
.jp-main{max-width:760px;margin:0 auto;}
.jp-main .jb-card{opacity:1;transform:none;}
.jp-closed{border:1px solid var(--accent,#FF5722);border-radius:18px;padding:1.1rem 1.2rem;margin:1rem 0 1.4rem;}
.jp-closed b{display:block;font-family:var(--font-display,'Space Grotesk'),system-ui,sans-serif;font-size:1.3rem;margin-bottom:.3rem;}
.jp-was{opacity:.75;font-size:.92rem;margin:.2rem 0 0;}
.jp-sim{display:grid;gap:.6rem;margin:0 0 1rem;padding:0;list-style:none;}
.jp-sim a{display:block;padding:.9rem 1rem;border:1px solid var(--line,rgba(127,127,127,.25));border-radius:14px;text-decoration:none;color:inherit;}
.jp-sim a:hover{border-color:var(--accent,#FF5722);}
.jp-sim b{display:block;}
.jp-sim span{font-size:.85rem;opacity:.72;}
.jp-more{display:flex;flex-wrap:wrap;gap:.6rem;margin:1.4rem 0 2.4rem;}
"""
JP_SCRIPT = r"""<script>
/* Apply clicks are counted with the job id and the share arm (utm_content A or E)
   the visitor came in on. A closed page fills "similar roles" from the live list. */
(function(){
  var v='direct';try{v=new URLSearchParams(location.search).get('utm_content')||'direct';}catch(e){}
  document.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('.jb-apply');if(!a)return;
    var c=a.closest('[data-id]');if(window.erjTrack)erjTrack('JobApplyClick',{content_name:'Job apply: '+(c?c.getAttribute('data-id'):''),content_ids:[c?c.getAttribute('data-id'):''],method:v,link_url:a.href});});
  var box=document.getElementById('jpSim');if(!box||!window.fetch)return;
  fetch('../data/live.json').then(function(r){return r.json();}).then(function(all){
    var fam=box.getAttribute('data-family'),same=all.filter(function(j){return j.f===fam;}),rest=all.filter(function(j){return j.f!==fam;});
    var pick=same.concat(rest).slice(0,4);if(!pick.length)return;
    box.innerHTML=pick.map(function(j){var d=document.createElement('div');d.textContent=j.t;var t=d.innerHTML;d.textContent=j.c+' · '+j.r;
      return '<li><a href="../'+j.id+'/"><b>'+t+'</b><span>'+d.innerHTML+'</span></a></li>';}).join('');box.hidden=false;
  }).catch(function(){});
})();
</script>"""


def _chrome():
    """Head, menu, footer and closing scripts taken from the board page."""
    board = open(PAGE, encoding="utf-8").read()
    head = board[board.index("<head>") + 6:board.index("</head>")]
    css = re.search(r'<style id="erjJobBoard">(.*?)</style>', head, re.S).group(1) + JP_CSS
    # the card styles keep their place in the cascade (after product.css) as a link
    head = re.sub(r'<style id="erjJobBoard">.*?</style>', "%JOBCSS%", head, flags=re.S)
    for drop in (r'<style id="erjButtons">.*?</style>',
                 r'<script type="application/ld\+json">.*?</script>', r'<noscript><style>.*?</style></noscript>\s*',
                 r'<title>.*?</title>\s*', r'<meta (?:name|property)="(?:description|og:[a-z:]+|twitter:[a-z:]+|robots)" content="[^"]*">\s*',
                 r'<meta content="[^"]*" (?:property|name)="(?:og|twitter):[a-z:]+"/>\s*', r'<link rel="canonical"[^>]*>\s*'):
        head = re.sub(drop, "", head, flags=re.S)
    foot = board[board.index('<footer class="foot'):]
    foot = foot[:foot.index("</a>", foot.index('class="wa-float"')) + 4]
    tail = "\n".join(re.findall(r'<script[^>]*src="\.\./erj-(?:theme|nav|config|alive|future)\.js[^"]*"[^>]*></script>', board)
                     + re.findall(r'<script>if\("serviceWorker".*?</script>', board)
                     + re.findall(r'<script>document\.addEventListener\("DOMContentLoaded",function\(\)\{var C=window\.ERJ_CONFIG.*?</script>', board))
    gtm = re.search(r"<!-- Google Tag Manager \(noscript\) -->.*?<!-- End Google Tag Manager \(noscript\) -->", board, re.S).group(0)
    up = lambda h: re.sub(r'((?:href|src)=")\.\./', r"\g<1>../../", h)
    return up(head), css, up(foot), up(tail), gtm


def job_page(j, live, chrome, css_v):
    head, _, foot, tail, gtm = chrome
    jid, title, company = j["id"], j["title"], j["company"]
    url = f"{SITE}/jobs/{jid}/"
    if live:
        h_title = f"{title} at {company}: remote job open to Nigeria | ERJ"
        og_title = f"{title} at {company}"
        desc = f"{j['type']} · {j['region']} · Salary: {j['salary']}. Open to applicants in Nigeria. Free CV check before you apply."
        robots = "index,follow,max-image-preview:large"
    else:
        h_title = f"Closed: {title} at {company} | ERJ"
        og_title = f"Closed: {title} at {company}"
        desc = "This role has closed. See similar remote roles that are open to applicants in Nigeria, checked twice a day."
        robots = "noindex,follow"
    meta = (f"<title>{e(h_title)}</title>\n"
            f'<meta name="description" content="{e(desc)}">\n<meta name="robots" content="{robots}">\n'
            f'<link rel="canonical" href="{url}">\n'
            f'<meta property="og:type" content="website">\n<meta property="og:url" content="{url}">\n'
            f'<meta property="og:title" content="{e(og_title)}">\n<meta property="og:description" content="{e(desc)}">\n'
            f'<meta property="og:image" content="{SITE}/preview-jobs.jpg">\n'
            '<meta property="og:image:width" content="1200">\n<meta property="og:image:height" content="630">\n'
            f'<meta property="og:image:alt" content="Everything Remote Job — Remote Job Board">\n'
            '<meta property="og:site_name" content="Everything Remote Job">\n<meta property="og:locale" content="en_NG">\n'
            '<meta name="twitter:card" content="summary_large_image">\n'
            f'<meta name="twitter:title" content="{e(og_title)}">\n<meta name="twitter:description" content="{e(desc)}">\n'
            f'<meta name="twitter:image" content="{SITE}/preview-jobs.jpg">\n')
    # charset stays the first thing in <head>; the preview tags follow it
    head = head.replace('<meta charset="UTF-8">', '<meta charset="UTF-8">\n' + meta, 1)
    head = head.replace("%JOBCSS%", f'<link rel="stylesheet" href="../job.css?v={css_v}">')
    fam = j.get("family") or ""
    if live:
        body = card(j, None, page=True).replace('<h3 class="jb-title">', '<h1 class="jb-title">', 1).replace("</h3>", "</h1>", 1)
    else:
        closed = j.get("closed")
        when = ""
        if closed:
            d = dt.date.fromisoformat(closed)
            when = f" It came down on {d.day} {d.strftime('%b %Y')}."
        body = (f'<div class="jp-closed" role="status"><b>This role has closed.</b>'
                f'<span>{e(title)} at {e(company)} is no longer taking applications.{when} Here are similar roles that are still open.</span></div>\n'
                f'<ul class="jp-sim" id="jpSim" data-family="{e(fam)}" hidden></ul>\n'
                f'<p class="jp-was">The role was: {e(title)} · {e(company)} · {e(j["region"])}</p>')
    field = urllib.parse.quote(fam)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>{head}</head>
<body>
{gtm}
<a class="skip-link" href="#job">Skip to the job</a>
<div id="erjNavMount"></div>
<script>window.ERJ_NAV={{active:'jobboard',base:'../../'}};</script>
<main>
<section class="jp-hero"><div class="wrap jp-main"><p class="jp-back"><a href="../">&larr; All remote jobs open to Nigeria</a></p></div></section>
<section id="job"><div class="wrap jp-main">
{body}
<div class="jp-more">
<a class="jb-pill" href="../?field={field}#board">More {e(fam) or "remote"} roles open to Nigeria &rarr;</a>
<a class="jb-pill" href="{CHANNEL_URL}" target="_blank" rel="noopener">Follow the WhatsApp channel &rarr;</a>
</div>
<p class="jb-safe"><span aria-hidden="true">🛡️</span><span><b>Stay safe:</b> always read the role on the employer&#8217;s own page before applying. No genuine employer asks you to pay to apply, buy equipment or pay for training.</span></p>
</div></section>
</main>
{foot}
{tail}
{JP_SCRIPT}
</body>
</html>
"""


def write_job_pages(live):
    """Write jobs/<id>/index.html for every live and archived role (a file is
    rewritten only when its text changes), jobs/job.css, and jobs/data/live.json
    for the closed pages' similar roles. Returns the number of files written."""
    chrome = _chrome()
    css = chrome[1]
    css_v = hashlib.sha1(css.encode()).hexdigest()[:8]
    wrote = 0

    def put(path, text):
        nonlocal wrote
        try:
            if open(path, encoding="utf-8").read() == text:
                return
        except FileNotFoundError:
            os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        wrote += 1

    put(os.path.join(JOBS, "job.css"), css.strip() + "\n")
    live_ids = {j["id"] for j in live}
    for j in load(F_ARCHIVE, {"listings": []})["listings"]:
        if j["id"] not in live_ids and re.fullmatch(r"[0-9a-f]{10}", j["id"]):
            put(os.path.join(JOBS, j["id"], "index.html"), job_page(j, False, chrome, css_v))
    for j in live:
        put(os.path.join(JOBS, j["id"], "index.html"), job_page(j, True, chrome, css_v))
    rows = [{"id": j["id"], "t": j["title"], "c": j["company"], "r": j["region"], "f": j["family"]}
            for j in sorted(live, key=lambda j: j.get("added", ""), reverse=True)]
    put(os.path.join(DATA, "live.json"), json.dumps(rows, ensure_ascii=False, separators=(",", ":")))
    return wrote


def sync_job_sitemap(live):
    """Live job pages are listed in the sitemap; closed ones (noindex) are not."""
    p = os.path.join(ROOT, "sitemap.xml")
    try:
        s = open(p, encoding="utf-8").read()
    except FileNotFoundError:
        return
    pat = re.compile(r"[ \t]*<url><loc>" + re.escape(SITE) + r"/jobs/([0-9a-f]{10})/</loc>.*?</url>\n?")
    have = {m.group(1) for m in pat.finditer(s)}
    want = {j["id"]: j for j in live}
    out = pat.sub(lambda m: m.group(0) if m.group(1) in want else "", s)
    add = "".join(f'  <url><loc>{SITE}/jobs/{i}/</loc><lastmod>{want[i].get("added") or today().isoformat()}</lastmod>'
                  f"<changefreq>weekly</changefreq><priority>0.5</priority></url>\n"
                  for i in sorted(want) if i not in have)
    out = out.replace("</urlset>", add + "</urlset>")
    if out != s:
        open(p, "w", encoding="utf-8").write(out)


def cmd_build(cfg, check=False):
    page, out, n = render(cfg)
    if check:
        if page != out:
            sys.exit("jobs/index.html is out of date: run python3 jobboard.py build")
        print("build: jobs/index.html is current")
        return
    if out != page:
        with open(PAGE, "w", encoding="utf-8") as f:
            f.write(out)
        touch_sitemap()
    t0 = today()
    live_now = [j for j in load(F_LIVE, {"listings": []})["listings"] if expiry(j, cfg) >= t0]
    update_teasers(live_now)
    write_alert_feed(live_now)
    pages = write_job_pages(live_now)
    sync_job_sitemap(live_now)
    print(f"build: {n} live listings rendered, {pages} job page file(s) written")


# ──────────────────────────────────────────────────────────────── main

def write_summary(log):
    """One-paragraph report used as the Action's commit message, so every run's
    result is readable in the repo history."""
    adds = log.get("added") or []
    micro = sum("micro1" in a for a in adds)
    merc = sum("Mercor" in a for a in adds)
    errs = [f"{k}: {v}" for k, v in (log.get("feeds") or {}).items() if not str(v).endswith("listings read")]
    lines = [f"Job board: daily update — {len(adds)} added ({micro} micro1, {merc} Mercor), "
             f"{len(log.get('closed') or [])} closed, {len(log.get('expired') or [])} expired"]
    if errs:
        lines += ["", "Feed errors:"] + [f"- {e}" for e in errs]
    feeds = log.get("feeds") or {}
    if "micro1" in feeds:
        lines += ["", f"micro1: {feeds['micro1']}"]
    path = os.environ.get("JOBBOARD_SUMMARY")
    if path:
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")


def print_log(log):
    """The run report goes to the Action log (Actions tab), not into the repo."""
    print("── run report ──")
    for k in ("feeds", "turned_away"):
        for a, b in log[k].items():
            print(f"{k}: {a}: {b}")
    for k in ("added", "closed", "expired"):
        for x in log[k]:
            print(f"{k}: {x}")
    for r in log.get("inbox") or []:
        for x in r["skipped"]:
            print(f"inbox turned away: {r['file']}: {x['title']}: {x['reason']}")


def main(argv):
    cfg = load(F_CONFIG, None)
    if cfg is None:
        sys.exit("missing jobs/data/config.json")
    cmd = argv[1] if len(argv) > 1 else "build"
    log = {"run": dt.datetime.now(WAT).isoformat(timespec="minutes"), "feeds": {}, "added": [],
           "closed": [], "expired": [], "turned_away": {}, "inbox": []}
    if cmd == "daily":
        log["inbox"] = cmd_inbox(cfg)
        if cfg["feeds"].get("enabled", True):
            cmd_fetch(cfg, log)
        cmd_direct(cfg, log)
        cmd_confirm(cfg, log)
        cmd_check(cfg, log)
        cmd_expire(cfg, log)
        cmd_build(cfg)
        print_log(log)
        write_summary(log)
    elif cmd == "confirm":
        cmd_confirm(cfg, log); cmd_expire(cfg, log); cmd_build(cfg); print_log(log)
    elif cmd == "selftest":
        selftest()
    elif cmd == "import":
        if len(argv) < 3:
            sys.exit("usage: jobboard.py import FILE.xlsx [--all]")
        win = None if "--all" in argv else cfg["sheet_window_days"]
        added, skipped = import_sheet(argv[2], cfg, window_days=win)
        cmd_confirm(cfg, log)
        print(f"import: {len(added)} added, {len(skipped)} turned away")
        cmd_expire(cfg, log)
        cmd_build(cfg)
    elif cmd == "inbox":
        cmd_inbox(cfg); cmd_confirm(cfg, log); cmd_expire(cfg, log); cmd_build(cfg)
    elif cmd == "fetch":
        cmd_fetch(cfg, log); cmd_confirm(cfg, log); cmd_build(cfg); print_log(log)
    elif cmd == "check":
        cmd_check(cfg, log); cmd_expire(cfg, log); cmd_build(cfg)
    elif cmd == "direct":
        cmd_direct(cfg, log); cmd_build(cfg)
    elif cmd == "build":
        if "--check" in argv:
            cmd_build(cfg, check=True)
        else:
            cmd_expire(cfg, log); cmd_build(cfg)
    elif cmd == "micro1-import":
        pages = [json.load(open(f, encoding="utf-8")) for f in argv[2:]]
        rows = [x for p in pages for x in (p.get("data") or [])]
        global get_json
        get_json = lambda url, timeout=30, tries=3: {"data": rows, "total": len(rows)}
        only = dict(cfg, feeds={"micro1": cfg["feeds"]["micro1"]})
        cmd_fetch(only, log)
        cmd_confirm(cfg, log)
        cmd_expire(cfg, log)
        cmd_build(cfg)
        print_log(log)
        write_summary(log)
    elif cmd == "remove":
        cmd_remove(argv[2]); cmd_build(cfg)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv)
