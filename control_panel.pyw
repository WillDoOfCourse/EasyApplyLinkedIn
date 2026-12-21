"""Job Bot control panel: Option 1 / Option 2 / Stop, plus live status and this run's counts.

Open with "Job Bot Control Panel.bat". Runs are started detached, so closing this window
(or Claude) never stops a run. Reads logs\\run_status.txt (written by run_bot.bat) and
logs\\daily_run.log. Self-check: venv\\Scripts\\python.exe control_panel.pyw --check
"""
import csv, subprocess, sys, time, webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LOG, STATUS = ROOT / "logs" / "daily_run.log", ROOT / "logs" / "run_status.txt"
APPLIED = ROOT / "all excels" / "all_applied_applications_history.csv"
SHEET = "https://docs.google.com/spreadsheets/d/1IvDIxtNv_7w7uM8ivVRMdRHz2QmnmRw1U1Ad0e34C-k/edit"
MODES = {"all": "Option 1: All jobs", "easy": "Option 2: Easy Apply only"}
HIDDEN = 0x08000000 | 0x00000200  # CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP: survives this window
STALE = 15 * 60                    # a "running" log silent this long probably died (PC slept/restarted)


def run_stats(log: str) -> tuple[dict, str]:
    '''Counts for one run log, and the job being worked on.'''
    s = {"Easy applied": 0, "External saved": 0, "Failed": 0, "Skipped": 0}
    external, current = False, ""
    for line in log.splitlines():
        if line.startswith('Trying to Apply to "'):
            current, external = line[len('Trying to Apply to "'):].split('" job')[0], False
        elif "Got the external application link" in line: external = True
        elif line.startswith("Successfully saved"): s["External saved" if external else "Easy applied"] += 1
        elif "Failed to apply!" in line or "Failed to Easy apply!" in line: s["Failed"] += 1
        elif "Skipping this job" in line: s["Skipped"] += 1
    return s, current


def state() -> tuple[str, str]:
    '''(state, mode): state is running / syncing / finished / idle / stalled.'''
    try: word, mode = STATUS.read_text().split()[:2]
    except Exception: word, mode = "idle", ""
    age = time.time() - LOG.stat().st_mtime if LOG.exists() else 1e9
    if word == "running" and age > STALE: word = "stalled"
    if word in ("finished", "idle") and age < 300: word = "running"  # e.g. a scheduled run_daily.bat
    return word, mode


def start(mode: str) -> None:
    if state()[0] in ("running", "syncing"): return
    STATUS.parent.mkdir(exist_ok=True)
    STATUS.write_text(f"running {mode}")  # show it at once; run_bot.bat rewrites it
    subprocess.Popen(["cmd", "/c", str(ROOT / "run_bot.bat"), mode], cwd=ROOT, creationflags=HIDDEN)


def stop() -> None:
    subprocess.Popen(["cmd", "/c", str(ROOT / "stop_bot.bat")], cwd=ROOT, creationflags=HIDDEN)


def all_time() -> int:
    try: return sum(1 for _ in csv.DictReader(open(APPLIED, encoding="utf-8-sig")))
    except Exception: return 0


def gui() -> None:
    import tkinter as tk
    w = tk.Tk(); w.title("Job Bot"); w.geometry("460x330"); w.resizable(False, False)
    big, norm = ("Segoe UI", 13, "bold"), ("Segoe UI", 10)
    bar = tk.Frame(w); bar.pack(pady=12)
    b1 = tk.Button(bar, text=MODES["all"], width=20, height=2, command=lambda: start("all"))
    b2 = tk.Button(bar, text=MODES["easy"], width=20, height=2, command=lambda: start("easy"))
    b1.grid(row=0, column=0, padx=4); b2.grid(row=0, column=1, padx=4)
    bs = tk.Button(w, text="Stop", width=42, height=1, bg="#c62828", fg="white", command=stop); bs.pack()
    status = tk.Label(w, font=big); status.pack(pady=(14, 2))
    job = tk.Label(w, font=norm, fg="#555", wraplength=430); job.pack()
    grid = tk.Frame(w); grid.pack(pady=10)
    cells = {}
    for i, k in enumerate(["Easy applied", "External saved", "Failed", "Skipped"]):
        tk.Label(grid, text=k, font=norm, fg="#555").grid(row=0, column=i, padx=10)
        cells[k] = tk.Label(grid, font=big); cells[k].grid(row=1, column=i)
    foot = tk.Frame(w); foot.pack(side="bottom", fill="x", pady=8)
    total = tk.Label(foot, font=norm, fg="#555"); total.pack(side="left", padx=12)
    tk.Button(foot, text="Open Sheet", command=lambda: webbrowser.open(SHEET)).pack(side="right", padx=12)

    def refresh():
        word, mode = state()
        label = MODES.get(mode, "")
        status.config(text={"running": f"Running  ·  {label}", "syncing": "Sending results to the Sheet…",
                            "finished": f"Finished  ·  {label}", "stalled": "Not responding – press Stop, then start again",
                            "idle": "Idle"}[word],
                      fg={"running": "#2e7d32", "syncing": "#1565c0", "stalled": "#c62828"}.get(word, "#333"))
        busy = word in ("running", "syncing")
        b1.config(state="disabled" if busy else "normal"); b2.config(state="disabled" if busy else "normal")
        s, current = run_stats(LOG.read_text(encoding="utf-8", errors="replace")) if LOG.exists() else ({k: 0 for k in cells}, "")
        for k, v in s.items(): cells[k].config(text=str(v))
        job.config(text=f"Now: {current}" if busy and current else ("Counts are for the last run." if not busy else ""))
        total.config(text=f"All time saved: {all_time()}")
        w.after(2000, refresh)

    refresh(); w.mainloop()


def check() -> None:
    log = "\n".join([
        'Trying to Apply to "PM | A" job. Job ID: 1', 'Got the external application link "x"', 'Successfully saved "PM | A" job.',
        'Trying to Apply to "PM | B" job. Job ID: 2', 'Easy Apply detected (aria-label).', 'Successfully saved "PM | B" job.',
        'Trying to Apply to "PM | C" job. Job ID: 3', 'Failed to Easy apply!',
        'Experience required 5 > Current Experience 3. Skipping this job!',
        'Trying to Apply to "PM | D" job. Job ID: 4',
    ])
    s, current = run_stats(log)
    assert s == {"Easy applied": 1, "External saved": 1, "Failed": 1, "Skipped": 1}, s
    assert current == "PM | D", current
    print("ok")


if __name__ == "__main__":
    check() if "--check" in sys.argv else gui()
