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

**What I learned :**
- A Git folder is a Databricks folder linked to a GitHub repo.
- .gitignore keeps secrets and data files out of Git.
- Git doesn't track empty folders, so each one needs a placeholder file.

**Next step:**
- Plan 001_schemas.sql and try to create catalog dld
> end

**What i build:**
- I created the catalog dld, 5 schemas raw, stg, core, meta, mart and 2 volumes landing and checkpoints in raw schema. and created a decision.md file in notes for writing my reasons for decision.
- nothing broke 
- commited the changes into github
> end

**Questions:**
-Which columns does meta.schema_migration need? (Think: the file name, the hash, and when it ran.)

-What should migrate.py do in each of these three cases: a new file, a file that ran before with the same hash, and a file that ran before with a different hash?
-The ledger table lives in meta, which 001 creates. How can the ledger record 001 if the table doesn’t exist yet when 001 runs?
