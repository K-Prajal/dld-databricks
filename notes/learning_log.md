# Learning log

## D1 Foundation

### 2026-10-15: Git folder connected to GitHub
**What I built:**
- A private GitHub repo `dld-databricks` with a Python .gitignore
- A Git folder in my Databricks workspace cloned from it
- The project folder skeleton (sql/ddl, etl, checks, tests, notebooks, notes)

**What broke:**
- Error: "The link to your GitHub account does not have access"
- Why: the Databricks GitHub app was linked, but not given access to this repo
- How I fixed it: on GitHub, Settings > Applications > Databricks > Configure, then added `dld-databricks` under "Only select repositories"

**What I learned (in my own words):**
- A Git folder is a Databricks folder linked to a GitHub repo.
- .gitignore keeps secrets and data files out of Git.
- Git doesn't track empty folders, so each one needs a placeholder file.

**Still unsure about:**
- Why the brief wants setup SQL kept in files instead of run once in the UI

**Next step:**
- Plan 001_schemas.sql and try to create catalog dld
