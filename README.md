# EasyApplyLinkedIn

A free, fully local LinkedIn job auto-applier. It searches LinkedIn, applies to **Easy Apply** jobs on its own, answers the application questions with a local AI, picks the best-fitting resume for each job, and logs every job to a Google Sheet. Jobs it can't apply to (external company sites) get a fit score and a link so you can apply yourself.

Built on [GodsScion/Auto_job_applier_linkedIn](https://github.com/GodsScion/Auto_job_applier_linkedIn) (MIT), with fixes for LinkedIn's 2026 UI and the additions listed below. The original README is in [docs/UPSTREAM_README.md](docs/UPSTREAM_README.md).

**Cost: $0.** No paid APIs. The AI runs on your own PC through [Ollama](https://ollama.com). The only outside traffic is LinkedIn, your own Google Sheet, and a version check against GitHub.

---

## What it does

| Feature | How |
|---|---|
| Auto-apply | Fills and submits LinkedIn Easy Apply forms (text, numbers, dropdowns, radios, checkboxes, cover letter). |
| Two run modes | **Option 1 – All jobs:** Easy Apply jobs are submitted; external jobs are saved with their company link. **Option 2 – Easy Apply only:** uses LinkedIn's Easy Apply filter (`f_AL=true`), so every job found is one it can submit. |
| Local AI answers | `qwen2.5:3b` (Ollama) answers questions not covered by your config, using your profile text and the job description. |
| Fit score | `nomic-embed-text` embeddings compare each job to your resumes (0–100). |
| Best resume per job | Several role-based resume versions; the closest match to the job is used. |
| No repeat uploads | Each resume version is uploaded to LinkedIn **once** under its own name. After that the bot just ticks the saved copy, so LinkedIn doesn't see a new upload on every application. |
| Pay check | Reads posted salaries (PHP / USD, monthly or yearly). When none is posted, it notes how likely the job is to meet the target (default PHP 100,000/month). |
| Company blacklist | Skips companies by keyword (`about_company_bad_words`). |
| Google Sheet log | Every applied or saved job goes to a Sheet: date, status, fit, ≥100k?, salary, title, company, location, work style, resume used, experience required, links, job ID. |
| Control panel | A small window with **Option 1**, **Option 2**, **Stop**, live status, and the current run's counts (applied, saved, failed, skipped). |

## Requirements

- Windows 10/11 (the `.bat` launchers are Windows; the Python code also runs elsewhere)
- Python 3.10+ and Google Chrome
- [Ollama](https://ollama.com/download) (free, runs on CPU)
- A LinkedIn account
- Optional: a Google account for the Sheet log

## Setup

### 1. Install

```powershell
git clone https://github.com/WillDoOfCourse/EasyApplyLinkedIn.git
cd EasyApplyLinkedIn
python -m venv venv
venv\Scripts\pip install -r requirements.txt
ollama pull qwen2.5:3b
ollama pull nomic-embed-text
```

### 2. Your details: `user_config.json`

Every default lives in `config/*.py` (each option is documented there and in [docs/](docs/)). Put **your** values in `user_config.json` in the project folder. It overrides the defaults and is git-ignored, so it never gets pushed. Main sections:

- `personals`: name, phone, city, gender, ethnicity, disability and veteran answers
- `questions`: years of experience, desired salary, notice period, citizenship, LinkedIn URL, headline, summary, cover letter, and `user_information_all` (free text about you that the AI reads before answering)
- `search`: `search_terms`, location, date posted, `about_company_bad_words` (blacklist), experience filters
- `settings`: `stop_before_submit` (`true` = dry run that stops at Review; `false` = live)

### 3. Resumes

Put one PDF per role in `all resumes/`, named after the role (for example `strategy_ops.pdf`, `ai_transformation.pdf`, `project_program.pdf`), plus a `.txt` copy of each with the same name, which is used for fit scoring. Then edit `RESUME_NAMES` in `runAiBot.py` to set the file name each version shows on LinkedIn (recruiters see it).

### 4. Log in to LinkedIn once

Run either option once. A Chrome window opens with the bot's own profile (`C:\temp\auto-job-apply-profile`). Log in to LinkedIn there yourself. The bot never types your password, and the session is remembered for later runs.

### 5. Google Sheet (optional)

1. Create a Sheet, then **Extensions → Apps Script** and paste in [`apps_script.gs`](apps_script.gs).
2. Change `SECRET` to any long random string.
3. **Deploy → New deployment → Web app**, Execute as **Me**, access **Anyone**. Copy the web app URL.
4. Create `sheet.json` in the project folder (git-ignored):

```json
{"url": "https://script.google.com/macros/s/XXXX/exec", "secret": "the same string as SECRET"}
```

After every run, `sync_sheet.py` sends new rows. Rows already sent are remembered in `all excels/synced_ids.txt`.

## Running it

Double-click **`Job Bot Control Panel.bat`**:

- **Option 1 – All jobs:** apply to Easy Apply jobs and save external ones for you
- **Option 2 – Easy Apply only:** apply only, via LinkedIn's Easy Apply filter
- **Stop:** ends the bot and its Chrome window
- **Open Sheet:** opens your log

Runs continue after you close the panel. Without the panel:

| File | Does |
|---|---|
| `Option 1 - All jobs.bat` | One run in mode `all` |
| `Option 2 - Easy Apply only.bat` | One run in mode `easy` |
| `stop_bot.bat` | Stop a run |
| `run_daily.bat` | Same as Option 1; point Windows Task Scheduler at it for a daily run |

Each run: start Ollama → run the bot (log: `logs\daily_run.log`) → sync to the Sheet (`logs\sync.log`). The status is in `logs\run_status.txt`.

## How questions get answered

1. **From your config first:** years of experience, salary (monthly by default; yearly or lakhs when asked), notice period, citizenship, phone, LinkedIn, headline, summary, cover letter, and demographic questions.
2. **Then the local AI,** for anything else. It reads `user_information_all` plus the job description. The fixed part of the prompt comes first, so Ollama caches it: the first question of a job takes ~30 s on CPU, the rest 1–3 s.
3. **Then cleanup for LinkedIn's validation:** "how many years" answers become whole numbers, salary answers become plain numbers, and fields LinkedIn marks invalid are answered again.
4. **Skipped on purpose:** "mark as top choice" and "follow company" checkboxes.

If a question still can't be answered, the job is skipped and logged as failed rather than submitted with a wrong answer.

## What stays on your PC

None of this is in the repo (see `.gitignore`):

- `user_config.json`: your answers and personal details
- `sheet.json`: Sheet URL and secret
- `all resumes/`, `resumes/variants.py`: your resumes
- `all excels/`, `logs/`: application history and run logs
- The Chrome profile with your LinkedIn session

## Tests

```powershell
venv\Scripts\python -m pytest -q
```

## Notes

- LinkedIn changes its page layout often. When it does, selectors in `runAiBot.py` may need updating.
- Automated applying is against LinkedIn's user agreement. Keep volumes modest, and use at your own risk.

## License

MIT. See [LICENSE](LICENSE) and [NOTICE](NOTICE). Original work © Sai Vignesh Golla.
