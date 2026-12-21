r"""Fit score, resume-variant pick, and salary read for a job description. Local only (Ollama).

    venv\Scripts\python.exe fit.py      # runs the self-check
"""
import json
import math
import re
import urllib.request
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RESUMES = ROOT / "all resumes"
DEFAULT_VARIANT = "strategy_ops"
OLLAMA = "http://localhost:11434/api/embed"
MODEL = "nomic-embed-text"

# Calibration knobs: raw cosine at which fit reads 0 and 100. Retune after a few real runs.
COS_LOW, COS_HIGH = 0.58, 0.84  # 2026-12 sample: unrelated jobs 0.55-0.64, good fits 0.76-0.83
TARGET_MONTHLY = 100_000
USD_TO_PHP = 58  # knob: update when the rate moves

# Company list for the ">=100k likely" guess when no salary is posted. Edit freely (lowercase substrings).
HIGH_PAYERS = [
    "google", "microsoft", "amazon", "meta", "grab", "gcash", "mynt", "maya", "gotyme", "tonik",
    "thinking machines", "mckinsey", "boston consulting", "bcg", "bain", "kearney", "oliver wyman",
    "shell", "procter", "p&g", "unilever", "nestl", "j.p. morgan", "jpmorgan", "citi", "hsbc",
    "standard chartered", "wells fargo", "macquarie", "lazada", "tiktok", "bytedance", "foodpanda",
    "uber", "airbnb", "canva", "atlassian", "visa", "mastercard", "deloitte", "ey ", "pwc", "kpmg",
]


def _embed(texts):
    req = urllib.request.Request(OLLAMA, json.dumps({"model": MODEL, "input": texts}).encode(),
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)["embeddings"]


def _cos(a, b):
    return sum(x * y for x, y in zip(a, b)) / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)))


@lru_cache(maxsize=1)
def _variants():
    names = sorted(p.stem for p in RESUMES.glob("*.txt"))
    vecs = _embed(["search_document: " + (RESUMES / f"{n}.txt").read_text(encoding="utf-8") for n in names])
    return list(zip(names, vecs))


def score(description, title=""):
    """-> (fit 0-100, best variant name). Raises if Ollama is down."""
    v = _embed(["search_query: " + f"{title}\n{description}"[:6000]])[0]
    name, cos = max(((n, _cos(v, vec)) for n, vec in _variants()), key=lambda t: t[1])
    fit = round(100 * (cos - COS_LOW) / (COS_HIGH - COS_LOW))
    return max(0, min(100, fit)), name


def best_resume(description, title=""):
    """PDF path for the best variant; falls back to the default variant if scoring fails."""
    try:
        name = score(description, title)[1]
    except Exception:
        name = DEFAULT_VARIANT
    return str(RESUMES / f"{name}.pdf")


# --- salary -------------------------------------------------------------------------------
_NUM = r"(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)\s*([kKmM])?\b"
_CUR = r"(₱|PHP|Php|php|P(?=\s?\d)|\$|USD)"
_RANGE = re.compile(_CUR + r"\s?" + _NUM + r"(?:\s*(?:-|–|to)\s*" + _CUR + r"?\s?" + _NUM + r")?")
_KEYWORD = re.compile(r"(?:salary|compensation|pay|package|gross)[^\n\d]{0,40}" + _NUM +
                      r"(?:\s*(?:-|–|to)\s*" + _NUM + r")?", re.I)


def _amount(num, suffix):
    v = float(num.replace(",", ""))
    return v * {"k": 1e3, "m": 1e6}.get((suffix or "").lower(), 1)


def _monthly(v, tail, usd):
    tail = tail.lower()
    if usd: v *= USD_TO_PHP
    if re.search(r"hour|/hr|hourly", tail): return v * 173
    if re.search(r"year|annum|annual|/yr|p\.a", tail): return v / 12
    if re.search(r"month|/mo|monthly", tail): return v
    return v / 12 if v > 400_000 else v  # no period stated: big numbers are yearly


def posted_salary(text):
    """-> (low, high) PHP per month if the text states a salary, else None."""
    if not text: return None
    found = []
    for m in _RANGE.finditer(text):
        usd = m.group(1) in ("$", "USD")
        lo = _amount(m.group(2), m.group(3))
        hi = _amount(m.group(5), m.group(6)) if m.group(5) else lo
        if m.group(6) and not m.group(3): lo = _amount(m.group(2), m.group(6))  # "80-100k"
        tail = text[m.end():m.end() + 25]
        found.append((_monthly(lo, tail, usd), _monthly(hi, tail, usd)))
    for m in _KEYWORD.finditer(text):
        lo = _amount(m.group(1), m.group(2))
        hi = _amount(m.group(3), m.group(4)) if m.group(3) else lo
        if m.group(4) and not m.group(2): lo = _amount(m.group(1), m.group(4))
        tail = text[m.end():m.end() + 25]
        found.append((_monthly(lo, tail, False), _monthly(hi, tail, False)))
    # ponytail: allowances/bonuses filtered only by size; a stated sign-on bonus could still be misread.
    found = [(lo, hi) for lo, hi in found if 15_000 <= hi <= 2_000_000]
    return max(found, key=lambda r: r[1]) if found else None


def below_target(text):
    s = posted_salary(text)
    return bool(s and s[1] < TARGET_MONTHLY)


_SENIOR = re.compile(r"\b(head|director|vp|vice president|principal|senior manager|sr\.? manager|lead|general manager)\b", re.I)
_MID = re.compile(r"\b(manager|senior|sr\.?|consultant|program|product manager|chief of staff)\b", re.I)


def salary_note(title, company, description, years_required=None):
    """Human label for the sheet: posted figure, or a guess marked (est.)."""
    s = posted_salary(description)
    if s:
        lo, hi = round(s[0], -3), round(s[1], -3)
        rng = f"₱{lo:,.0f}" if lo == hi else f"₱{lo:,.0f}–{hi:,.0f}"
        return f"Posted {rng}/mo", ("Yes" if hi >= TARGET_MONTHLY else "No")
    level = 2 if _SENIOR.search(title or "") else 1 if _MID.search(title or "") else 0
    if any(c in (company or "").lower() for c in HIGH_PAYERS): level += 1
    try:
        if int(years_required) >= 5: level += 1
    except (TypeError, ValueError):
        pass
    return "Not posted", ["Unlikely (est.)", "Possible (est.)", "Likely (est.)"][min(level, 2)]


if __name__ == "__main__":
    assert posted_salary("Salary: PHP 80,000 - 120,000 per month") == (80000, 120000)
    assert posted_salary("₱1.2M annually plus bonuses") == (100000, 100000)
    assert posted_salary("Php 60k-70k monthly, ₱2,000 rice allowance") == (60000, 70000)
    assert posted_salary("We manage P&L for 3,000 stores") is None
    assert posted_salary("Compensation: 90,000 - 110,000") == (90000, 110000)
    assert posted_salary("Salary: 85K PHP/month\nAbout the job") == (85000, 85000)  # LinkedIn chip
    assert posted_salary("Salary: 80K–120K PHP/month") == (80000, 120000)
    assert below_target("Salary range ₱45,000 - ₱55,000") and not below_target("no salary here")
    assert salary_note("Head of Strategy", "X", "")[1] == "Likely (est.)"
    assert salary_note("Operations Analyst", "X", "")[1] == "Unlikely (est.)"
    assert salary_note("Operations Analyst", "Grab", "")[1] == "Possible (est.)"
    print("salary checks ok")
    try:
        good = score("Strategy and Operations Manager for a logistics company: drive cost modeling, cross-functional programs, AI process automation, last-mile operations.", "Strategy & Operations Manager")
        bad = score("Registered nurse for night shift in a hospital ICU, BLS certification required.", "ICU Nurse")
        print("fit good:", good, "bad:", bad)
        assert good[0] > bad[0]
    except OSError as e:
        print("Ollama not reachable, skipped fit check:", e)
