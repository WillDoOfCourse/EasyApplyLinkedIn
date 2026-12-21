r"""Score new rows from the bot's history CSVs and append them to the Google Sheet.

    venv\Scripts\python.exe sync_sheet.py

Needs sheet.json: {"url": "<Apps Script web app URL>", "secret": "<same SECRET as in apps_script.gs>"}.
Without it, rows are only written to all excels/jobs_for_sheet.csv (import that manually).
"""
import csv
import json
import sys
import urllib.request
from pathlib import Path

import fit

ROOT = Path(__file__).resolve().parent
APPLIED = ROOT / "all excels" / "all_applied_applications_history.csv"
FAILED = ROOT / "all excels" / "all_failed_applications_history.csv"
SYNCED = ROOT / "all excels" / "synced_ids.txt"
LOCAL = ROOT / "all excels" / "jobs_for_sheet.csv"
CONFIG = ROOT / "sheet.json"

HEADER = ["Date", "Status", "Fit", "≥100k?", "Salary", "Title", "Company", "Location", "Work style",
          "Resume used", "Exp. required", "Apply / job link", "LinkedIn link", "Job ID"]
csv.field_size_limit(10**9)


def read(path):
    if not path.exists(): return []
    with open(path, newline="", encoding="utf-8-sig") as f:  # -sig: tolerate a BOM (Excel re-saves)
        return list(csv.DictReader(f))


def applied_rows(done):
    for r in read(APPLIED):
        key = "A" + r["Job ID"]
        if key in done: continue
        about, title, company = r.get("About Job", ""), r.get("Title", ""), r.get("Company", "")
        try:
            score, variant = fit.score(about, title)
        except Exception as e:  # Ollama down: keep the row, leave fit blank
            print("fit failed:", e)
            score, variant = "", ""
        salary, likely = fit.salary_note(title, company, about, r.get("Experience required"))
        ext = r.get("External Job link", "")
        status = "Applied" if ext == "Easy Applied" else ("Apply manually (questions)" if ext.startswith("Manual") else "Apply manually")
        link = r.get("Job Link", "") if ext.startswith(("Easy", "Manual")) else ext
        date = r.get("Date Applied", "") if status == "Applied" else r.get("Date Posted", "")
        yield key, [str(date)[:16], status, score, likely, salary, title, company, r.get("Work Location", ""),
                    r.get("Work Style", ""), r.get("Resume", "") if status == "Applied" else f"use {variant}.pdf",
                    r.get("Experience required", ""), link,
                    r.get("Job Link", ""), r["Job ID"]]


def failed_rows(done):
    for r in read(FAILED):
        key = "F" + r["Job ID"]
        if key in done or r.get("External Job link") == "Skipped": continue  # skips are filtered-out jobs
        yield key, [r.get("Date Tried", "")[:16], "Failed: " + r.get("Assumed Reason", "")[:60], "", "", "", "", "", "",
                     "", r.get("Resume Tried", ""), "", r.get("Job Link", ""), r.get("Job Link", ""), r["Job ID"]]


def post(cfg, rows):
    body = json.dumps({"secret": cfg["secret"], "header": HEADER, "rows": rows}).encode()
    req = urllib.request.Request(cfg["url"], body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:  # Apps Script 302 -> GET is followed automatically
        reply = r.read().decode()
    if not reply.startswith("ok"): raise RuntimeError("Sheet refused: " + reply[:200])


def main():
    done = set(SYNCED.read_text().split()) if SYNCED.exists() else set()
    new = list(applied_rows(done)) + list(failed_rows(done))
    print(f"{len(new)} new rows")
    if not new: return

    write_header = not LOCAL.exists()
    with open(LOCAL, "a", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        if write_header: w.writerow(HEADER)
        w.writerows(row for _, row in new)

    if not CONFIG.exists():
        print("No sheet.json yet; rows saved to", LOCAL)
        return
    cfg = json.loads(CONFIG.read_text())
    for i in range(0, len(new), 200):
        batch = new[i:i + 200]
        post(cfg, [row for _, row in batch])
        with open(SYNCED, "a") as f:  # mark only after the sheet accepted them
            f.writelines(k + "\n" for k, _ in batch)
    print("sent to sheet")


if __name__ == "__main__":
    sys.exit(main())
