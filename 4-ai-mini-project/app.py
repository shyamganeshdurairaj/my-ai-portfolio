"""Internship Opportunity Matcher - Streamlit + Pandas + Groq (openai/gpt-oss-20b).

Design rule: pandas does all filtering, counting and skill-overlap maths.
The AI only (1) extracts a profile, (2) ranks a pandas-made shortlist and
explains it, (3) drafts a cover note. Every AI output is validated in Python.
"""
import json
import os
from datetime import date

import pandas as pd
import streamlit as st
from groq import Groq

# ----------------------------- constants ------------------------------------
MODEL = "openai/gpt-oss-20b"
SAMPLE_PATH = "data/internships.csv"
REQUIRED_COLS = [
    "internship_id", "company", "role", "skills_required",
    "mode", "city", "stipend", "deadline",
]
MODES = ["Remote", "Onsite", "Hybrid"]
SHORTLIST_SIZE = 15  # candidates sent to the AI (chosen by pandas)
TOP_N = 5

# ----------------------------- prompts --------------------------------------
PROFILE_PROMPT = """You extract a student profile from free text.
Return ONLY raw JSON (no markdown, no code fences, no commentary) with exactly these keys:
{"skills": ["..."], "interests": ["..."], "preferred_cities": ["..."], "preferred_mode": "Remote" or "Onsite" or "Hybrid" or null}

Rules:
- Include only skills the student explicitly states. Never add or guess skills.
- Use short lowercase skill names such as "python" or "sql".
- Ignore and do NOT output gender, college name or place of origin.
- If something is not mentioned, use an empty list or null.

Student text:
{student_text}"""

RANK_PROMPT = """You are an internship matching assistant.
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
{candidates_json}"""

COVER_NOTE_PROMPT = """Write a short cover note (maximum 150 words) for an internship application.

Rules:
- Mention ONLY skills that appear in the student's skills list below.
- Do NOT invent skills, experience, projects, marks, achievements or certificates.
- Do NOT mention any skill that is not in the student's list.
- Do not mention gender, college name or place of origin.
- Polite, professional tone. Start with "Dear Hiring Team," and end with "Sincerely," followed by "[Your Name]".

Student profile:
{profile_json}

Internship:
{internship_json}"""


# ----------------------------- data helpers ---------------------------------
def read_csv_safe(source):
    """Read a CSV and raise ValueError with a clear message if it is unusable."""
    try:
        df = pd.read_csv(source)
    except pd.errors.EmptyDataError:
        raise ValueError("The file is empty.")
    except Exception as e:
        raise ValueError(f"The file could not be read as a CSV: {e}")
    if df.empty:
        raise ValueError("The file has a header but no data rows.")
    df.columns = [str(c).strip() for c in df.columns]
    missing = [c for c in REQUIRED_COLS if c not in df.columns]
    if missing:
        raise ValueError("Missing required column(s): " + ", ".join(missing))
    return df


def clean_dataframe(df):
    """Type-clean the data. Returns (clean_df, list_of_warning_strings)."""
    warns = []
    df = df[REQUIRED_COLS].copy()
    df["internship_id"] = df["internship_id"].astype(str).str.strip()

    blank = df["internship_id"].isin(["", "nan", "None"])
    if blank.any():
        warns.append(f"Dropped {int(blank.sum())} row(s) with a blank internship_id.")
        df = df[~blank]

    dup = df.duplicated("internship_id", keep="first")
    if dup.any():
        warns.append(f"Dropped {int(dup.sum())} row(s) with a duplicate internship_id.")
        df = df[~dup]

    df["deadline"] = pd.to_datetime(df["deadline"], errors="coerce")
    bad = df["deadline"].isna()
    if bad.any():
        warns.append(f"Dropped {int(bad.sum())} row(s) with an unparseable deadline.")
        df = df[~bad]

    df["stipend"] = pd.to_numeric(df["stipend"], errors="coerce").fillna(0)
    for col in ["company", "role", "skills_required", "mode", "city"]:
        df[col] = df[col].fillna("").astype(str).str.strip()
    df["mode"] = df["mode"].str.title()
    df["deadline"] = df["deadline"].dt.normalize()

    if df.empty:
        raise ValueError("No usable rows remain after cleaning the data.")
    return df.reset_index(drop=True), warns


def filter_active(df, today):
    """Keep only internships whose deadline is today or later. Returns (active, expired_count)."""
    keep = df["deadline"] >= pd.Timestamp(today)
    active = df[keep].copy()
    active["days_left"] = (active["deadline"] - pd.Timestamp(today)).dt.days
    return active, int((~keep).sum())


def apply_filters(df, modes, cities, min_stipend):
    out = df
    if modes:
        out = out[out["mode"].isin(modes)]
    if cities:
        out = out[out["city"].isin(cities)]
    out = out[out["stipend"] >= min_stipend]
    return out.copy()


def skill_set(text):
    return {s.strip().lower() for s in str(text).split(";") if s.strip()}


def score_candidates(df, student_skills):
    """Add matched_skills, missing_skills and skill_overlap_pct (all pandas/python, no AI)."""
    stu = {s.strip().lower() for s in student_skills if s.strip()}
    req = df["skills_required"].apply(skill_set)
    out = df.copy()
    out["matched_skills"] = req.apply(lambda r: sorted(r & stu))
    out["missing_skills"] = req.apply(lambda r: sorted(r - stu))
    out["skill_overlap_pct"] = [
        round(len(m) / len(r), 2) if len(r) else 0.0
        for m, r in zip(out["matched_skills"], req)
    ]
    return out


def make_shortlist(scored):
    return scored.sort_values(
        ["skill_overlap_pct", "deadline"], ascending=[False, True]
    ).head(SHORTLIST_SIZE)


def candidates_payload(shortlist):
    """Only the columns the ranking prompt needs; plain Python types for json."""
    rows = []
    for _, r in shortlist.iterrows():
        rows.append({
            "internship_id": str(r["internship_id"]),
            "role": r["role"],
            "company": r["company"],
            "skills_required": r["skills_required"],
            "mode": r["mode"],
            "city": r["city"],
            "stipend": int(r["stipend"]),
            "matched_skills": list(r["matched_skills"]),
            "skill_overlap_pct": float(r["skill_overlap_pct"]),
        })
    return rows


def countdown_text(days_left):
    days_left = int(days_left)
    if days_left <= 0:
        return "Last day today"
    return "1 day left" if days_left == 1 else f"{days_left} days left"


# ----------------------------- AI output validation -------------------------
def strip_code_fences(text):
    t = text.strip()
    if t.startswith("```"):
        t = t.split("\n", 1)[1] if "\n" in t else t[3:]
        t = t.rstrip()
        if t.endswith("```"):
            t = t[:-3]
    return t.strip()


def parse_json(text, expected_type):
    """Parse AI text as JSON of expected_type (list or dict). Returns None if invalid."""
    t = strip_code_fences(text)
    candidates = [t]
    open_ch, close_ch = ("[", "]") if expected_type is list else ("{", "}")
    s, e = t.find(open_ch), t.rfind(close_ch)
    if s != -1 and e > s:
        candidates.append(t[s:e + 1])
    for c in candidates:
        try:
            obj = json.loads(c)
        except (json.JSONDecodeError, ValueError):
            continue
        if isinstance(obj, expected_type):
            return obj
    return None


def validate_profile(obj):
    if not isinstance(obj, dict):
        return None

    def str_list(v):
        if not isinstance(v, list):
            return []
        return [str(x).strip() for x in v if str(x).strip()]

    mode = obj.get("preferred_mode")
    mode = str(mode).strip().title() if mode else None
    if mode not in MODES:
        mode = None
    return {
        "skills": str_list(obj.get("skills")),
        "interests": str_list(obj.get("interests")),
        "preferred_cities": str_list(obj.get("preferred_cities")),
        "preferred_mode": mode,
    }


def validate_ranking(items, valid_ids):
    """Keep only real ids, drop duplicates, clamp scores. Returns (clean, rejected_ids)."""
    clean, rejected, seen = [], [], set()
    for it in items:
        if not isinstance(it, dict):
            continue
        iid = str(it.get("internship_id", "")).strip()
        if iid not in valid_ids:
            rejected.append(iid or "(blank)")
            continue
        if iid in seen:
            continue
        try:
            score = int(round(float(it.get("match_score", 0))))
        except (TypeError, ValueError):
            score = 0
        score = max(0, min(100, score))
        reason = str(it.get("reason", "")).strip() or "No reason provided."
        seen.add(iid)
        clean.append({"internship_id": iid, "match_score": score, "reason": reason})
    clean.sort(key=lambda x: x["match_score"], reverse=True)
    return clean[:TOP_N], rejected


def fallback_ranking(shortlist):
    """Pandas-only ranking used when the AI output is unusable."""
    out = []
    for _, r in shortlist.head(TOP_N).iterrows():
        out.append({
            "internship_id": str(r["internship_id"]),
            "match_score": int(round(r["skill_overlap_pct"] * 100)),
            "reason": "Ranked by skill overlap computed in pandas (fallback, no AI).",
        })
    return out


def _norm_text(s):
    return " ".join("".join(ch if ch.isalnum() or ch in "+#" else " " for ch in s.lower()).split())


def note_claims_unlisted(note, missing_skills):
    """Return required skills the student did NOT list but that appear in the note."""
    padded = f" {_norm_text(note)} "
    return [s for s in missing_skills if f" {_norm_text(s)} " in padded]


# ----------------------------- Groq -----------------------------------------
def get_api_key():
    key = None
    try:
        key = st.secrets.get("GROQ_API_KEY")
    except Exception:
        key = None  # no secrets file present
    return key or os.getenv("GROQ_API_KEY")


def call_groq(prompt, api_key):
    client = Groq(api_key=api_key)
    resp = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.2,
    )
    text = resp.choices[0].message.content
    if not text or not text.strip():
        raise ValueError("The AI returned an empty response.")
    return text.strip()


def split_list(text):
    return [x.strip() for x in text.split(",") if x.strip()]


# ----------------------------- UI -------------------------------------------
def main():
    st.set_page_config(page_title="Internship Opportunity Matcher", page_icon="🎯", layout="wide")
    st.title("🎯 Internship Opportunity Matcher")
    st.caption("Match a student profile to open internships. Filters and numbers come from pandas; AI writes explanations only.")

    api_key = get_api_key()
    if not api_key:
        st.error("GROQ_API_KEY is missing. Add it to .streamlit/secrets.toml or set it as an environment variable (see .env.example).")
        st.stop()

    # ---- 1. data ----
    st.header("1. Internship data")
    use_sample = st.checkbox("Use sample data", value=False)
    uploaded = st.file_uploader("Upload internships.csv", type=["csv"])

    if use_sample:
        if not os.path.exists(SAMPLE_PATH):
            st.error(f"{SAMPLE_PATH} not found. Run `python generate_data.py` first.")
            st.stop()
        source = SAMPLE_PATH
    elif uploaded is not None:
        source = uploaded
    else:
        st.info("Upload a CSV file or tick 'Use sample data' to begin.")
        st.stop()

    try:
        raw = read_csv_safe(source)
        df, warns = clean_dataframe(raw)
    except ValueError as e:
        st.error(str(e))
        st.stop()
    for w in warns:
        st.warning(w)

    st.dataframe(raw)

    # ---- deadline filter (pandas, before any AI step) ----
    today = date.today()
    active, expired_count = filter_active(df, today)

    st.sidebar.header("Filters")
    modes = st.sidebar.multiselect("Mode", MODES, default=MODES)
    cities = st.sidebar.multiselect("City (empty = all; Remote rows have city 'Remote')", sorted(active["city"].unique()))
    min_stipend = st.sidebar.number_input("Minimum stipend (INR / month)", min_value=0, step=1000, value=0)

    filtered = apply_filters(active, modes, cities, min_stipend)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Rows in file", len(df))
    c2.metric(f"Expired (before {today})", expired_count)
    c3.metric("Open internships", len(active))
    c4.metric("After filters", len(filtered))

    if active.empty:
        st.warning("All internships in this file have expired. Nothing to match.")
        st.stop()
    if filtered.empty:
        st.warning("No internships match the current filters. Relax the mode, city or stipend filters.")
        st.stop()

    # ---- 2. profile ----
    st.header("2. Student profile")
    st.caption("Do not enter real personal or confidential data.")
    student_text = st.text_area(
        "Describe your skills, interests and preferred location",
        placeholder="e.g. I know Python, SQL and Excel, I like data analysis and want a hybrid internship in Chennai.",
        height=120,
    )
    st.session_state.setdefault("p_skills", "")
    st.session_state.setdefault("p_interests", "")
    st.session_state.setdefault("p_cities", "")
    st.session_state.setdefault("p_mode", "Any")

    if st.button("Extract profile"):
        if not student_text.strip():
            st.warning("Please type something about your skills first.")
        else:
            try:
                raw_ai = call_groq(PROFILE_PROMPT.replace("{student_text}", student_text.strip()), api_key)
                prof = validate_profile(parse_json(raw_ai, dict))
                if prof is None:
                    st.warning("The AI returned an invalid profile. Please fill the fields below by hand.")
                else:
                    st.session_state["p_skills"] = ", ".join(prof["skills"])
                    st.session_state["p_interests"] = ", ".join(prof["interests"])
                    st.session_state["p_cities"] = ", ".join(prof["preferred_cities"])
                    st.session_state["p_mode"] = prof["preferred_mode"] or "Any"
                    if not prof["skills"]:
                        st.warning("No skills were found in your text. Add skills below.")
            except Exception as e:
                st.error(f"Groq API error while extracting the profile: {e}")

    st.markdown("**Review and edit the profile** (comma-separated):")
    st.text_input("Skills", key="p_skills")
    st.text_input("Interests", key="p_interests")
    st.text_input("Preferred cities", key="p_cities")
    st.selectbox("Preferred mode", ["Any"] + MODES, key="p_mode")

    profile = {
        "skills": split_list(st.session_state["p_skills"]),
        "interests": split_list(st.session_state["p_interests"]),
        "preferred_cities": split_list(st.session_state["p_cities"]),
        "preferred_mode": None if st.session_state["p_mode"] == "Any" else st.session_state["p_mode"],
    }

    # ---- 3. ranking ----
    st.header("3. Top 5 internships")
    if st.button("Find top 5"):
        if not profile["skills"]:
            st.warning("The profile has no skills. Add at least one skill before matching.")
        else:
            scored = score_candidates(filtered, profile["skills"])
            shortlist = make_shortlist(scored)
            no_match = bool(scored["skill_overlap_pct"].max() == 0)
            valid_ids = set(shortlist["internship_id"])
            used_ai = True
            ranked = []
            try:
                prompt = (RANK_PROMPT
                          .replace("{profile_json}", json.dumps(profile))
                          .replace("{candidates_json}", json.dumps(candidates_payload(shortlist))))
                items = parse_json(call_groq(prompt, api_key), list)
                if items is None:
                    st.warning("The AI returned invalid JSON. Showing a pandas-only fallback ranking.")
                else:
                    ranked, rejected = validate_ranking(items, valid_ids)
                    if rejected:
                        st.warning("Rejected ids that are not in the candidate list: " + ", ".join(rejected))
                    if not ranked:
                        st.warning("The AI returned no valid recommendations. Showing a pandas-only fallback ranking.")
            except Exception as e:
                st.error(f"Groq API error while ranking: {e}")
            if not ranked:
                ranked, used_ai = fallback_ranking(shortlist), False

            # Merge with CSV data by id so card details never come from the AI text
            lookup = shortlist.set_index("internship_id")
            rows = []
            for rank, it in enumerate(ranked, start=1):
                r = lookup.loc[it["internship_id"]]
                rows.append({
                    "rank": rank, "id": it["internship_id"], "score": it["match_score"],
                    "reason": it["reason"], "role": r["role"], "company": r["company"],
                    "city": r["city"], "mode": r["mode"], "stipend": int(r["stipend"]),
                    "deadline": r["deadline"].strftime("%Y-%m-%d"), "days_left": int(r["days_left"]),
                    "matched": list(r["matched_skills"]), "missing": list(r["missing_skills"]),
                })
            st.session_state["results"] = {"rows": rows, "no_match": no_match, "used_ai": used_ai, "profile": profile}
            st.session_state.pop("cover_note", None)

    res = st.session_state.get("results")
    if res:
        if res["no_match"]:
            st.info("No skill matches found. Showing the closest options; none of them match your listed skills.")
        if not res["used_ai"]:
            st.caption("Fallback ranking (no AI).")
        for r in res["rows"]:
            with st.container(border=True):
                st.subheader(f"#{r['rank']}  {r['role']} at {r['company']}")
                st.markdown(
                    f"**Match score:** {r['score']}/100  |  **ID:** {r['id']}  |  **Mode:** {r['mode']}  |  "
                    f"**City:** {r['city']}  |  **Stipend:** ₹{r['stipend']:,}/month"
                )
                st.markdown(f"**Deadline:** {r['deadline']}  ({countdown_text(r['days_left'])})")
                st.markdown(f"**Why:** {r['reason']}")
                st.caption(
                    "Matched skills: " + (", ".join(r["matched"]) or "none")
                    + "  |  Skills to build: " + (", ".join(r["missing"]) or "none")
                )

        # ---- 4. cover note ----
        st.header("4. Cover note for the top match")
        if st.button("Draft cover note"):
            top = res["rows"][0]
            used_profile = res["profile"]
            try:
                prompt = (COVER_NOTE_PROMPT
                          .replace("{profile_json}", json.dumps({
                              "skills": used_profile["skills"],
                              "interests": used_profile["interests"],
                          }))
                          .replace("{internship_json}", json.dumps({
                              "role": top["role"], "company": top["company"],
                              "city": top["city"], "mode": top["mode"],
                              "skills_student_has_that_match": top["matched"],
                          })))
                note = call_groq(prompt, api_key)
                flagged = note_claims_unlisted(note, top["missing"])
                st.session_state["cover_note"] = {"text": note, "flagged": flagged}
            except Exception as e:
                st.error(f"Groq API error while drafting the cover note: {e}")

        cn = st.session_state.get("cover_note")
        if cn:
            if cn["flagged"]:
                st.warning("Review needed: the note mentions skills you did not list: " + ", ".join(cn["flagged"]))
            st.code(cn["text"], language=None)  # the code block has a built-in copy button
            st.download_button("Download cover note (.txt)", cn["text"], file_name="cover_note.txt", mime="text/plain")

    st.divider()
    st.caption(
        "Responsible AI: Expired internships are removed by code before the AI step. Counts and filters are computed in pandas. "
        "AI writes explanations and the cover note only; every recommended ID is verified against the CSV. "
        "Cover notes must not claim skills you did not list. Review all AI output before use. Use synthetic data only."
    )


if __name__ == "__main__":
    main()
