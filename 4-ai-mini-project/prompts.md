# Prompts used (v1 - currently in app.py)

All prompts are stored as constants at the top of `app.py`. Placeholders in `{braces}` are filled by Python.
The model is `openai/gpt-oss-20b` via the Groq API. Temperature is 0.2.

## 1. PROFILE_PROMPT - extract the student profile as JSON

```
You extract a student profile from free text.
Return ONLY raw JSON (no markdown, no code fences, no commentary) with exactly these keys:
{"skills": ["..."], "interests": ["..."], "preferred_cities": ["..."], "preferred_mode": "Remote" or "Onsite" or "Hybrid" or null}

Rules:
- Include only skills the student explicitly states. Never add or guess skills.
- Use short lowercase skill names such as "python" or "sql".
- Ignore and do NOT output gender, college name or place of origin.
- If something is not mentioned, use an empty list or null.

Student text:
{student_text}
```

## 2. RANK_PROMPT - rank a pandas-made shortlist and explain each match

```
You are an internship matching assistant.
You are given a student profile and a list of CANDIDATE internships that were already
filtered for deadlines and pre-scored by code. Choose up to 5 best matches.

Return ONLY raw JSON (no markdown, no code fences, no commentary): a list of objects with keys
"internship_id" (string, copied exactly from the candidates), "match_score" (integer 0-100), "reason" (one or two sentences).

Rules:
- Use ONLY internship_id values that appear in the candidates. Never invent an id.
- Base the reason only on the student's listed skills and interests and the candidate's data (matched_skills, skill_overlap_pct, mode, city, stipend).
- If matched_skills is empty, say clearly that there is no skill match. Do not pretend there is one.
- Do not use gender, college name or place of origin. Do not do any arithmetic; use the numbers given.

Student profile:
{profile_json}

Candidates:
{candidates_json}
```

## 3. COVER_NOTE_PROMPT - short honest cover note for the top match

```
Write a short cover note (maximum 150 words) for an internship application.

Rules:
- Mention ONLY skills that appear in the student's skills list below.
- Do NOT invent skills, experience, projects, marks, achievements or certificates.
- Do NOT mention any skill that is not in the student's list.
- Do not mention gender, college name or place of origin.
- Polite, professional tone. Start with "Dear Hiring Team," and end with "Sincerely," followed by "[Your Name]".

Student profile:
{profile_json}

Internship:
{internship_json}
```

---

# Prompt change v2 (to apply AFTER the first round of testing)

The assignment asks for ONE prompt change, a re-test, and an honest report. `app.py` currently contains v1.
Suggested change to `RANK_PROMPT`: add this rule to the Rules list.

```
- match_score must follow skill_overlap_pct: a candidate with a higher skill_overlap_pct must not get a lower match_score than one with a lower skill_overlap_pct, unless the student's preferred mode or city clearly favours the lower one (say so in the reason).
```

How to measure: for the same profiles, count how many of the 5 returned results are in descending order of `skill_overlap_pct` (or explained as an exception). Record before/after in `test-log.md`.
Report the result honestly, even if it did not help.
