# Test Log

Sample data: `data/internships.csv` (96 synthetic rows, generated on 2026-12-16: 16 expired, 2 with deadline today, 80 open).

**How these were run.** Tests marked **Pass (code)** were run offline against the app's Python functions (data loading, validation, deadline filter, filters, skill scoring, AI-output validation) with the Groq call not involved. Tests marked **Pending (API)** need a real `GROQ_API_KEY` and the running Streamlit UI; run them yourself and replace the word Pending with Pass or Fail.

| Test # | Input | Expected | Actual (Pass/Fail) | Notes |
|---|---|---|---|---|
| 1 | Normal: tick "Use sample data" | Preview shows 96 rows; 16 expired removed; 80 open shown in the metrics | Pass (code) | Verified: 96 rows, 16 expired, 80 open |
| 2 | Normal: profile skills "python, sql" | Pandas shortlist of 15 candidates sorted by skill overlap; AI returns up to 5 valid IDs with score and reason | Pass (code) for shortlist (15 rows, best overlap 0.5). Ranking text: Pending (API) | Check every card ID exists in the CSV |
| 3 | Normal: mode filter = Remote only | Only Remote rows remain | Pass (code) | 24 Remote rows, all mode = Remote |
| 4 | Normal: city filter = Chennai | Only Chennai rows remain | Pass (code) | 2 rows. Note: Remote rows have city "Remote", and mode + city filters combine with AND (Remote + Chennai = 0 rows) |
| 5 | Normal: free text "I know Python, SQL and Excel and like data analysis" then Extract profile | Valid JSON profile; skills filled in the editable fields | Pending (API) | Also confirm no gender, college or origin appears |
| 6 | Normal: Draft cover note for the top match | Note under 150 words; mentions only listed skills; copy button and download work | Pending (API) | Python check for unlisted skills verified (flags "docker", ignores listed skills) |
| 7 | Edge: profile skills "underwater basket weaving" (no match) | Info message "No skill matches found"; closest options shown; reasons do not claim a match | Pass (code) for scoring and fallback (max overlap 0.0, fallback works). AI reason text: Pending (API) | Read the AI reasons for false claims |
| 8 | Edge: internship with deadline = today | Kept, shown as "Last day today"; deadline yesterday is removed | Pass (code) | Verified with two test rows; sample data also has 2 rows due today |
| 9 | Edge: AI returns an invented ID (INT9999), a duplicate and a score of 250 | Invented ID rejected with a warning; duplicate dropped; score clamped to 100 | Pass (code) | Also verified: code-fenced JSON is parsed, non-JSON text returns None and triggers fallback ranking |
| 10 | Invalid: empty file (0 bytes) | st.error "The file is empty." and the app stops | Pass (code) | Header-only file gives "header but no data rows" |
| 11 | Invalid: CSV with wrong columns (a,b) | st.error listing the missing columns | Pass (code) | All 8 required columns listed |
| 12 | Invalid: click Extract profile or Find top 5 with empty text or no skills | st.warning shown and no API call made | Pending (API) | Checked by reading the code path; confirm in the UI |

## Prompt change and re-test

See `prompts/prompts.md`, section "Prompt change v2". Fill in after running tests 2, 5 and 7 again.

| Item | Before (v1) | After (v2) |
|---|---|---|
| Prompt change made | - | Added a rule that match_score must follow skill_overlap_pct |
| Results in correct overlap order (out of 5) | _fill in_ | _fill in_ |
| Reasons that falsely claim a skill match (test 7) | _fill in_ | _fill in_ |
| Did it help? | - | _write an honest answer_ |
