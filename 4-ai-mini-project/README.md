# Internship Opportunity Matcher

Matches a student's profile to open internships and explains each match. Built with Streamlit, Pandas and the Groq API.

## Problem and Dataset Source

Students struggle to find internships that fit their skills and that are still open for applications.
This app takes a free-text description of skills, interests and location preferences, removes expired internships, and returns the top 5 matches with a score, a reason, and a deadline countdown, plus a cover note for the best match.

- Dataset: `data/internships.csv`, 96 rows of **synthetic** data created by `generate_data.py` (fictional companies, no real or personal data).
- Columns: `internship_id, company, role, skills_required, mode, city, stipend, deadline`.
- The sample deadlines are relative to the day the script runs. Re-run `python generate_data.py` to refresh them.

## AI Workflow and Prompts

1. **Pandas (before any AI):** validate the CSV, parse deadlines, **remove expired internships using today's date** (a deadline of today is kept), apply mode, city and stipend filters.
2. **AI - profile extraction:** free text becomes a JSON profile (skills, interests, cities, mode). The student can edit it.
3. **Pandas - shortlist:** skill overlap is computed per internship and the top 15 candidates are chosen. Only these rows and only the needed columns go to the AI. The whole CSV is never sent.
4. **AI - ranking:** returns up to 5 `internship_id`, `match_score` and `reason` as JSON.
5. **Python validation:** every returned ID must exist in the candidate list; invented IDs are rejected with a warning; duplicates dropped; scores clamped. If nothing valid remains, a pandas-only fallback ranking is shown.
6. **AI - cover note** for the top match, followed by a Python check for skills the student did not list.

All prompts are in `prompts/prompts.md` and as constants at the top of `app.py`.

## Model Used

`openai/gpt-oss-20b` via the Groq API.

## Test Results

See `test-log.md` (12 tests: 5 normal, 3 edge cases, 4 invalid or validation cases).
Summary: _update after you run the tests with your API key._

## Improvement and Re-test

_Describe the ONE prompt change you made (a suggested change is in `prompts/prompts.md`), the re-test results, and whether it actually helped. Be honest._

## Responsible AI Checks

- Expired internships are removed by code before the AI step and never shown.
- Every recommended `internship_id` is verified against the data; invented IDs are rejected.
- All counts, filters and skill-overlap numbers are computed in pandas, not by the AI.
- Cover notes must not claim skills the student did not list (prompt rule plus a Python check that warns).
- Gender, college name and place of origin are not used for ranking and the prompts tell the AI to ignore them.
- Synthetic data only. No real personal or confidential data. The API key is read from Streamlit secrets or the environment and is never committed.

## Live App Link

_Add your Streamlit Community Cloud link here after deployment._

## Run locally

1. `pip install -r requirements.txt`
2. `python generate_data.py`
3. Create `.streamlit/secrets.toml` containing `GROQ_API_KEY = "your_groq_api_key_here"` (or set the `GROQ_API_KEY` environment variable; see `.env.example`).
4. `streamlit run app.py`
5. Tick "Use sample data" in the app.

## Deploy on Streamlit Community Cloud

1. Push the repo to GitHub (the `.gitignore` keeps `.env` and `secrets.toml` out).
2. Create a new app on share.streamlit.io, pointing to `app.py`.
3. In the app's Settings > Secrets add `GROQ_API_KEY = "your key"`.
