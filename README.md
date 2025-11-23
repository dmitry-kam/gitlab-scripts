# GitLab Scripts

Utility scripts for working with corporate GitLab instances without requiring admin access.

## Scripts

### 1. Failed Jobs Statistics Collector (`gitlab_cicd_stats_collector.py`)

Python script collecting failed CI/CD job statistics via GitLab GraphQL API.

This tool helps gather CI/CD insights and manage GitLab workflows efficiently.
It may be of interest to team leads who need to assess pipeline performance,
runner load, and overall CI/CD health without involving GitLab administrators.

**Output CSV columns:**
Job Name, Stage, Duration, Branch, Author, Failed Date, Job ID, Allow Failure

Configure `GITLAB_URL`, `GITLAB_TOKEN`, `DAYS_LIMIT`, and `OUTPUT_FILE` in the script.

**Enables teams to independently gather actionable CI/CD metrics for:**
- Analyzing pipeline stability
- Identifying frequent failures
- Assessing runner workload
- Making data-driven infrastructure decisions
- Presenting evidence-based proposals to management

No admin privileges required - just API access and Python.

### 2. Name Replacement in MR Comments (`replace_name.js`)

Browser console script that fixes incorrectly transliterated names in merge request comments (e.g. for print/save).

**Usage:** F12 → Paste → Configure `oldName` and `newName` variables → Run