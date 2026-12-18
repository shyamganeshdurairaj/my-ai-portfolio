"""Create synthetic data/internships.csv (fictional companies, no real data)."""
import os
import random
from datetime import date, timedelta

import pandas as pd

random.seed(47)
TODAY = date.today()
N_ROWS = 96
N_EXPIRED = 16   # deadline already passed
N_TODAY = 2      # deadline exactly today (must still be shown)

ROLES = {
    "Data Analyst Intern": ["python", "sql", "excel", "pandas", "power bi", "statistics"],
    "Machine Learning Intern": ["python", "scikit-learn", "pandas", "numpy", "statistics", "tensorflow"],
    "Web Developer Intern": ["html", "css", "javascript", "react", "git", "node.js"],
    "Backend Developer Intern": ["python", "django", "sql", "rest api", "git", "docker"],
    "Digital Marketing Intern": ["seo", "social media", "content writing", "google analytics", "canva"],
    "Content Writing Intern": ["content writing", "seo", "editing", "research", "wordpress"],
    "UI/UX Design Intern": ["figma", "wireframing", "user research", "prototyping", "canva"],
    "Business Analyst Intern": ["excel", "sql", "power bi", "communication", "documentation"],
    "Cyber Security Intern": ["networking", "linux", "python", "wireshark", "security basics"],
    "Mobile App Intern": ["flutter", "dart", "firebase", "git", "rest api"],
    "Cloud & DevOps Intern": ["linux", "docker", "aws", "git", "python", "ci/cd"],
    "HR Operations Intern": ["communication", "excel", "recruitment", "documentation", "ms office"],
    "Finance Analyst Intern": ["excel", "accounting", "financial modelling", "statistics", "ms office"],
}
COMPANIES = [
    "Nimbus Labs", "BlueOrbit Tech", "Greenleaf Analytics", "Pixel Forge", "Kaveri Systems",
    "Orchid Software", "Lumen Works", "Vertex Minds", "Sunrise Digital", "Terra Cloudworks",
    "Quill & Co", "Zenith Data", "Maple Bridge", "Coral Apps", "Ironwood Security",
    "Skyline Media", "Pinnacle Finserv", "Ember Studio", "Harbor Logic", "Aster Robotics",
]
CITIES = ["Chennai", "Bengaluru", "Hyderabad", "Pune", "Mumbai", "Delhi", "Coimbatore", "Kochi", "Ahmedabad"]
STIPENDS = [0, 5000, 8000, 10000, 12000, 15000, 18000, 20000, 25000, 30000, 35000]

# Deadline offsets in days: expired (negative), today (0), future (1..60)
offsets = (
    [-random.randint(1, 30) for _ in range(N_EXPIRED)]
    + [0] * N_TODAY
    + [random.randint(1, 60) for _ in range(N_ROWS - N_EXPIRED - N_TODAY)]
)
random.shuffle(offsets)

rows = []
for i, off in enumerate(offsets, start=1):
    role = random.choice(list(ROLES))
    skills = random.sample(ROLES[role], k=random.randint(3, min(5, len(ROLES[role]))))
    mode = random.choices(["Remote", "Onsite", "Hybrid"], weights=[3, 4, 3])[0]
    city = "Remote" if mode == "Remote" else random.choice(CITIES)
    rows.append({
        "internship_id": f"INT{i:04d}",
        "company": random.choice(COMPANIES),
        "role": role,
        "skills_required": ";".join(skills),
        "mode": mode,
        "city": city,
        "stipend": random.choice(STIPENDS),
        "deadline": (TODAY + timedelta(days=off)).strftime("%Y-%m-%d"),
    })

os.makedirs("data", exist_ok=True)
pd.DataFrame(rows).to_csv("data/internships.csv", index=False)
print(f"Wrote data/internships.csv with {len(rows)} rows "
      f"({N_EXPIRED} expired, {N_TODAY} due today) relative to {TODAY}.")
print("Re-run this script if the deadlines look old, so the sample stays current.")
