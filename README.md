# Intelligent Consent Manager (ICM)

A **Python + Django + SQLite** web application with **Hybrid AI/ML & LLM integration**, built from the *Software Requirements Specification for Intelligent Consent Manager (Version 1.0)* (Prepared by Mohibur Rahman, Nirmali Saikia, and Mrinabh Baruah).

---

## Key Features

1. **Authentication & RBAC (`accounts/`)** — Registration, login/logout, and strict `USER` / `ADMIN` role enforcement (`FR-01` to `FR-03`).
2. **Consent Management (`consent/`)** — View purposes, grant/deny/withdraw consent, track `GRANTED`, `DENIED`, `WITHDRAWN`, and `NOT DECIDED` states, and inspect timestamped Consent History (`FR-04` to `FR-08`).
3. **Permission Engine + AI/ML & LLM (`permission_engine/`)** — Automated data-access verification (`FR-09`), `scikit-learn` TF-IDF + Logistic Regression clause risk classifier, Dark-Pattern Detector, and Hybrid Gemini/OpenAI LLM integration with offline heuristic fallback.
4. **Audit Logging (`audit/`)** — Immutable audit trail of logins, consent transitions, permission checks, and policy analyses (`FR-10`).
5. **Admin Panel (`admin_panel/`)** — System metrics dashboard, purpose creation/toggling, and filterable consent/audit record views (`FR-11`, `FR-12`).

---

## Step-by-Step Setup & Run Guide (Windows)

### 1. Open Project & Create Virtual Environment
```cmd
cd C:\Users\nirmali\.gemini\antigravity\scratch\intelligent-consent-manager
python -m venv .venv
```

Activate the environment:
- **Command Prompt (`cmd.exe`)**:
  ```cmd
  .venv\Scripts\activate.bat
  ```
- **PowerShell**:
  ```powershell
  .\.venv\Scripts\Activate.ps1
  ```

### 2. Install Dependencies (`requirements.txt`)
```cmd
pip install -r requirements.txt
```

### 3. Initialize Database & Seed Demo Data
```cmd
python manage.py makemigrations
python manage.py migrate
python manage.py seed_icm
```
Demo credentials created by `seed_icm`:
- **Standard User**: `demo_user` / `User@12345`
- **Administrator**: `admin` / `Admin@12345`

### 4. (Optional) Configure an LLM API Key
The AI Policy Analyzer works offline out of the box (`ML + Heuristic Fallback`). To enable live LLM summaries:
- **Command Prompt (`cmd.exe`)**:
  ```cmd
  set GEMINI_API_KEY=your-gemini-api-key
  ```
- **PowerShell**:
  ```powershell
  $env:GEMINI_API_KEY = "your-gemini-api-key"
  ```

### 5. Run the Application
```cmd
python manage.py runserver
```
Open **http://127.0.0.1:8000/** in your browser.

---

## Running Automated Tests

### Run Pytest Suite (`tests/test_engine.py`)
```cmd
pytest
```
Or explicitly:
```cmd
pytest tests/test_engine.py -v
```

### Run Full Django Test Suite
```cmd
python manage.py test
```

---

## Git Initialization Commands

Run these commands inside `C:\Users\nirmali\.gemini\antigravity\scratch\intelligent-consent-manager` to initialize version control and push to GitHub:

```cmd
git init
git add .
git commit -m "Initial commit: Intelligent Consent Manager with Django, ML/LLM, and tests"
git branch -M main
git remote add origin https://github.com/<your-username>/intelligent-consent-manager.git
git push -u origin main
```

*(A `.gitignore` file is included so `.venv/`, `db.sqlite3`, `__pycache__/`, and `.pytest_cache/` are excluded from Git.)*
