TEZPUR UNIVERSITY
Department of Computer Science & Engineering

## Intelligent Consent Manager

### Coding and Testing Demonstration

Submitted by:
Mohibur Rahman (CSM25019)
Nirmali Saikia (CSM25063)
Mrinabh Baruah (CSM25018)

---

## Contents

1. Introduction
2. Implementation overview
3. Algorithms and logic
   3.1 ML clause classification
   3.2 Dark-pattern detection
   3.3 Hybrid LLM integration
   3.4 Permission Engine
4. Integration
5. Backend
   5.1 URL routing and API
   5.2 Role-based access control
   5.3 Consent lifecycle (Grant, Deny, Withdraw)
   5.4 Audit logging
   5.5 Database
6. Robustness
7. Error handling
8. Testing
   8.1 Approach
   8.2 Test evidence
   8.3 Use case: analysing a high-risk cookie banner
   8.4 Measurable validation
   8.5 Requirement coverage
   8.6 Demonstration steps
9. Limitations and conclusion
Appendix A. Running the project

# 1. Introduction

This report describes the coding and testing of our Software Engineering project, the Intelligent Consent Manager (ICM). The idea is straightforward. Users register on the platform, review the data-use purposes an organisation has defined, and explicitly grant, deny or withdraw consent for each one. Every decision is timestamped and preserved in an immutable history. A Permission Engine automatically determines whether a requested data operation is allowed based on the user's current consent status. On top of this, the system integrates AI/ML and LLM capabilities: a scikit-learn clause risk classifier, a dark-pattern detector and an optional Gemini or OpenAI LLM summariser analyse privacy policies and cookie banners and present the results in plain English.

The front end uses Django templates with HTML and CSS. The back end uses Python 3.14 with Django 5.2 and an SQLite database. Machine learning uses scikit-learn (TF-IDF + Logistic Regression), and the LLM integration calls the Google Gemini or OpenAI REST API through Python's built-in urllib, with an offline heuristic fallback that requires no API key or internet.

We built the project following the SRS and its modular architecture (Section 4.5). The five Django apps were developed in order: first accounts (authentication and RBAC), then audit (append-only logging), consent (purpose and consent management), permission_engine (the Permission Engine and AI/ML analyser), and admin_panel (the administrator dashboard and governance views). The rest of this report covers the implementation (Section 2), algorithms (3), integration (4), backend (5), robustness (6), error handling (7), and testing (8).

# 2. Implementation overview

The project keeps the modular five-app layout from the SRS. Each app maps to one SRS module, and they communicate through Django's ORM and Python service functions. The folders look like this:

```
intelligent-consent-manager/
  manage.py
  requirements.txt
  icm_project/          settings.py, urls.py, wsgi.py
  accounts/             models.py, forms.py, views.py, decorators.py
  audit/                models.py, services.py, views.py
  consent/              models.py, services.py, views.py
                        management/commands/seed_icm.py
  permission_engine/    ml_analyzer.py, llm_analyzer.py, engine.py
                        sample_policies.py, views.py
  admin_panel/          forms.py, views.py
  templates/            base.html, home.html, accounts/, consent/,
                        permission_engine/, audit/, admin_panel/
  static/css/           styles.css
  tests/                test_engine.py
```

Two parts of the code are kept apart from the web layer on purpose. The ML classifier and dark-pattern detector in `ml_analyzer.py` import nothing from Django; they receive raw text and return plain Python dictionaries. The Permission Engine in `engine.py` receives a user object and a purpose code and returns a dataclass, calling the ML classifier only when optional request context is provided. This separation made both components much easier to test with pytest outside of Django views.

Table 1 shows what was built for each group of SRS requirements.

| Requirements | What was built | Main files |
|---|---|---|
| FR-01 Registration | Validated signup with unique email, password strength checks, role locked to USER | `accounts/forms.py`, `accounts/views.py` |
| FR-02 Login | Authenticated login/logout with Django sessions, audit logging of success and failure | `accounts/views.py` |
| FR-03 Role-Based Access | USER and ADMIN roles, `@role_required("ADMIN")` decorator blocking non-admins with 403 | `accounts/models.py`, `accounts/decorators.py` |
| FR-04 View Purposes | Active consent purposes displayed with risk level, data category, retention period | `consent/views.py` (dashboard_view) |
| FR-05 Grant Consent | Atomic grant with decided_at timestamp, ConsentHistory entry, AuditLog entry | `consent/services.py` (grant_consent) |
| FR-06 Withdraw Consent | Atomic withdrawal only from GRANTED state, withdrawn_at timestamp recorded | `consent/services.py` (withdraw_consent) |
| FR-07 Consent Status | Four explicit statuses: GRANTED, DENIED, WITHDRAWN, NOT DECIDED | `consent/models.py` (ConsentRecord.Status) |
| FR-08 Consent History | Append-only chronological log of every status transition per user per purpose | `consent/models.py` (ConsentHistory) |
| FR-09 Permission Engine | Automated verification of consent status + ML context risk scoring + dark-pattern warnings | `permission_engine/engine.py` |
| FR-10 Audit Logging | Immutable audit trail for logins, failed logins, consent changes, permission checks, policy analyses | `audit/models.py`, `audit/services.py` |
| FR-11 Admin Dashboard | Total users, consent counts (GRANTED/WITHDRAWN/DENIED/NOT DECIDED), ML accuracy, recent activity | `admin_panel/views.py` |
| FR-12 Consent Records | Filterable view of all user consent records by status and purpose | `admin_panel/views.py` |

# 3. Algorithms and logic

## 3.1 ML clause classification

The AI/ML component that carries the most logic is the clause risk classifier in `permission_engine/ml_analyzer.py`. It uses a scikit-learn Pipeline with two stages: a `TfidfVectorizer` (1-gram and 2-gram, English stop-words removed) and a `LogisticRegression` classifier (C=2.5, max_iter=600). The pipeline is trained on 40 hand-labelled privacy policy clauses distributed equally across four risk categories:

| Category | Label | Base risk weight | Example clause |
|---|---|---|---|
| LOW_RISK | Low Risk / Essential | 15 | "Your password is salted and hashed, and we never sell your data." |
| MODERATE_ANALYTICS | Moderate Risk / Analytics | 45 | "We collect anonymized page load timings to improve stability." |
| HIGH_RISK_SHARING | High Risk / Data Sharing | 85 | "We share your identifiers with third-party data brokers." |
| DARK_PATTERN | Dark Pattern / Manipulative | 92 | "Checkboxes are pre-selected by default unless you uncheck every partner." |

For each input clause, the classifier returns class probabilities. The risk score is computed as a probability-weighted sum across all four classes:

```
risk_score = sum(probability[class] * weight[class])
           = P(LOW)*15 + P(MODERATE)*45 + P(HIGH)*85 + P(DARK)*92
```

This means a clause the classifier is uncertain about gets a blended score rather than jumping between categories. When analysing a full policy, the text is split into sentences, each is scored, and the overall policy score combines the average clause score (55% weight) with the peak clause score (45% weight), plus a dark-pattern penalty of up to 20 points. The final score (0-100) maps to a risk level:

| Score range | Risk level |
|---|---|
| 0 - 31 | LOW |
| 32 - 54 | MEDIUM |
| 55 - 74 | HIGH |
| 75 - 100 | CRITICAL |

The pipeline is cached with `@lru_cache(maxsize=1)` so it is trained once at startup and reused for all subsequent requests. Cross-validation uses 5-fold Stratified K-Fold on the training data to report accuracy in the Admin Dashboard and Policy Analyser UI.

## 3.2 Dark-pattern detection

The dark-pattern detector in the same module uses five regex-based rules, each scanning clause text for manipulative consent tactics. It runs independently from the ML classifier and flags patterns even if the classifier misses them. The rules are shown in Table 2.

| Rule | Severity | What it catches | Recommendation |
|---|---|---|---|
| Pre-Selected Consent | HIGH | pre-selected, checked by default, automatically consent, by continuing to browse | Require explicit, unchecked opt-in toggles |
| Confirmshaming | MEDIUM | "No thanks, I hate saving money", guilt-inducing opt-out labels | Use neutral labels such as "Decline optional cookies" |
| Asymmetric Friction / Obstruction | HIGH | Accept all in one click vs manage 140 toggles across 12 screens | Provide symmetric one-click Reject All button |
| Forced Bundling / Cookie Wall | HIGH | Marketing consent as mandatory condition, blocked from viewing unless accepted | Decouple optional tracking from core service access |
| Third-Party Monetization | HIGH | sell or monetize data, data brokers, retained indefinitely, waive your right | Avoid data brokers and enforce finite retention |

Each finding returns the rule name, severity, evidence quote, explanation and recommendation. The number of findings contributes to the dark-pattern penalty in the overall risk score.

## 3.3 Hybrid LLM integration

The LLM integration in `permission_engine/llm_analyzer.py` adds a natural-language summary layer on top of the ML analysis. The function `analyze_policy_hybrid()` works in three modes:

1. **Hybrid ML + Gemini LLM:** When a Gemini API key is provided (environment variable `GEMINI_API_KEY` or pasted into the UI), the ML pre-assessment and policy text are sent to `gemini-2.5-flash` via the Google Generative Language REST API. The LLM returns structured JSON with a plain-English summary, data-collected bullets, third-party sharing details, user rights and a recommended action.

2. **Hybrid ML + OpenAI LLM:** When an OpenAI API key is provided instead, the same prompt is sent to `gpt-4o-mini` via the OpenAI Chat Completions API with `response_format: json_object`.

3. **ML + Heuristic Fallback (offline):** When no API key is available, or when the LLM call fails (timeout, HTTP error), the system falls back to `_offline_heuristic_synthesis()`. This function generates the same structured output locally by scanning the policy text for keyword patterns (email, cookie, location, biometric, third-party, opt-out, delete) and combining them with the ML clause assessments. No internet connection is required.

The prompt sent to the LLM is shown below. It includes the ML risk pre-assessment so the LLM can refine rather than repeat the analysis:

```
You are a privacy compliance and consent analyst for Intelligent Consent Manager.
Analyze the privacy policy / consent banner below and return ONLY valid JSON with keys:
{
  "summary": "2-3 sentence plain-English summary for a non-technical user",
  "data_collected": ["short bullet 1", ...],
  "third_party_sharing": ["short bullet 1"],
  "user_rights": ["short bullet 1"],
  "recommended_action": "One of: Safe to Accept | Accept Essential Only |
                         Review Carefully | Reject / High Risk"
}

Policy Title: {title}
ML Pre-Assessment Risk Score: {score}/100 ({level})
ML Dark Patterns Detected: {count}

Policy Text:
{text (first 6000 characters)}
```

All LLM calls use Python's built-in `urllib.request` with a 15-second timeout, so no third-party HTTP library is required.

## 3.4 Permission Engine

The Permission Engine in `permission_engine/engine.py` is the main intelligent decision-making component described in SRS FR-09. The function `verify_permission()` takes a user, a purpose code and an optional request-context description, and returns a `PermissionDecision` dataclass with the following fields:

```python
@dataclass
class PermissionDecision:
    allowed: bool
    purpose_code: str
    purpose_title: str
    consent_status: str
    consent_status_label: str
    reason: str
    ml_category: str
    ml_risk_score: int
    warnings: List[str]
```

The decision logic follows five steps:

1. Check that the `ConsentPurpose` exists and `is_active` (otherwise DENIED: purpose not found / inactive).
2. Look up the user's `ConsentRecord` for this purpose. If the status is NOT_DECIDED, DENIED or WITHDRAWN, permission is DENIED with the appropriate reason.
3. If `expires_at` is set and in the past, permission is DENIED (consent expired).
4. If a `request_context` string is provided, run `classify_clause()` and `detect_dark_patterns()` on it. Attach ML risk warnings if the context is flagged as HIGH_RISK_SHARING or DARK_PATTERN.
5. If status is GRANTED and not expired, permission is ALLOWED.

Every call, whether allowed or denied, writes a `PERMISSION_CHECK` entry to the AuditLog with the full decision details and ML risk score.

# 4. Integration

The five Django apps are joined through Django's URL routing, the ORM, and Python service functions. The root URL configuration in `icm_project/urls.py` mounts each app under its own prefix:

| URL prefix | App | Purpose |
|---|---|---|
| `/accounts/` | accounts | Registration, login, logout |
| `/consent/` | consent | Dashboard, consent actions, history |
| `/permission/` | permission_engine | Permission verification, AI policy analyser |
| `/audit/` | audit | Personal audit logs |
| `/admin-panel/` | admin_panel | Admin dashboard, purpose management, records, audit |
| `/django-admin/` | Django admin | Built-in admin interface for direct DB inspection |

One user interaction passes through the system in this order:

1. The user registers at `/accounts/register/`. The form validates input, hashes the password with PBKDF2, creates a `User` with `role=USER` and writes a `USER_REGISTERED` AuditLog entry.
2. After login, the Consent Dashboard at `/consent/dashboard/` queries all active `ConsentPurpose` rows and left-joins them with the user's `ConsentRecord` rows to build the purpose-status matrix.
3. When the user clicks Grant, the POST goes to `/consent/action/<id>/`. Inside `transaction.atomic()`, the service updates `ConsentRecord`, appends to `ConsentHistory` and writes an AuditLog, all in one transaction.
4. An application needing data calls the Permission Engine at `/permission/verify/`. The engine checks the purpose, the consent record, the expiration and optionally the ML risk of the request context, logs the result, and returns ALLOWED or DENIED.
5. The user pastes a privacy policy into `/permission/analyzer/`. The ML classifier scores each clause, the dark-pattern detector flags manipulative patterns, and optionally the LLM adds a plain-English summary. The result is saved to `PolicyAnalysis` and displayed.
6. The administrator views system-wide metrics, consent records and audit logs at `/admin-panel/dashboard/`.

# 5. Backend

## 5.1 URL routing and API

Table 3 lists all routes. Every route that changes state uses POST and is protected by Django's CSRF middleware. Views that return user-specific data filter by `request.user`.

| Method | Path | Protection | Purpose |
|---|---|---|---|
| GET/POST | `/accounts/register/` | Public | User registration with validation |
| GET/POST | `/accounts/login/` | Public | User authentication |
| POST | `/accounts/logout/` | Login required | Sign out (POST only) |
| GET | `/consent/dashboard/` | Login required | View purposes and consent statuses |
| POST | `/consent/action/<id>/` | Login required | Grant, Deny or Withdraw consent |
| GET | `/consent/history/` | Login required | View personal consent history |
| GET/POST | `/permission/verify/` | Login required | Permission Engine verification |
| GET/POST | `/permission/analyzer/` | Login required | AI/ML + LLM policy analyser |
| GET | `/audit/logs/` | Login required | Personal audit trail |
| GET | `/admin-panel/dashboard/` | ADMIN role | System metrics and recent activity |
| GET/POST | `/admin-panel/purposes/` | ADMIN role | Create and manage consent purposes |
| POST | `/admin-panel/purposes/<id>/toggle/` | ADMIN role | Activate or deactivate a purpose |
| GET | `/admin-panel/records/` | ADMIN role | Filterable consent records (FR-12) |
| GET | `/admin-panel/audit-logs/` | ADMIN role | System-wide audit log viewer |

## 5.2 Role-based access control

An administrator must only access admin routes (FR-03). We enforce this in the server, not only in the navigation. The `@role_required("ADMIN")` decorator in `accounts/decorators.py` checks the user's role before the view runs. If a USER attempts to access an admin route, the decorator returns HTTP 403 Forbidden and writes an `UNAUTHORIZED_ACCESS_ATTEMPT` entry to the AuditLog with the user's identity and the requested path. The security tests confirm this by logging in as a regular user and requesting all four admin routes.

```python
def role_required(*allowed_roles):
    def decorator(view_func):
        @login_required
        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            has_access = request.user.role in allowed_roles or (
                "ADMIN" in allowed_roles and request.user.is_superuser
            )
            if not has_access:
                log_audit_event(
                    action="UNAUTHORIZED_ACCESS_ATTEMPT",
                    actor=request.user,
                    resource=request.path,
                    status=AuditLog.Status.DENIED,
                    ...
                )
                return HttpResponseForbidden("403 Forbidden: ...")
            return view_func(request, *args, **kwargs)
        return _wrapped_view
    return decorator
```

## 5.3 Consent lifecycle (Grant, Deny, Withdraw)

Consent state changes are the core of the system. The service function `_apply_consent_transition()` in `consent/services.py` runs inside `transaction.atomic()` with `select_for_update()` on the `ConsentRecord` row, so two simultaneous requests for the same (user, purpose) pair are serialised. Within one transaction it:

1. Gets or creates the `ConsentRecord`.
2. Validates the transition (withdrawal is only allowed from GRANTED).
3. Updates the status and timestamps (`decided_at`, `withdrawn_at`).
4. Appends a `ConsentHistory` entry with `previous_status` and `new_status`.
5. Writes an AuditLog entry (`CONSENT_GRANTED`, `CONSENT_DENIED` or `CONSENT_WITHDRAWN`).

If any step fails, the entire transaction rolls back and no partial state is saved.

## 5.4 Audit logging

The audit module provides `log_audit_event()` as a single entry point used by all other modules. Every AuditLog record stores the actor, target user, action code, resource identifier, status (SUCCESS, DENIED, FAILED or INFO), free-text details and the client IP address. The Django admin registration for AuditLog sets `has_add_permission = False` and `has_delete_permission = False`, so audit records cannot be created or deleted through the admin interface, preserving integrity (SRS NFR 4.4).

## 5.5 Database

The project uses SQLite (`db.sqlite3`), configured in `settings.py`. Django's ORM creates all tables through migrations. Table 4 lists the six application tables.

| Table | Primary key | Key columns | Purpose |
|---|---|---|---|
| `accounts_user` | id (auto) | username, email, password (PBKDF2 hash), role, organisation | User accounts and RBAC |
| `consent_consentpurpose` | id (auto) | code (unique slug), title, description, data_category, retention_period, risk_level, is_active | Data-use purposes managed by admins |
| `consent_consentrecord` | id (auto) | user_id (FK), purpose_id (FK), status, decided_at, withdrawn_at, expires_at | Current consent state per (user, purpose), unique together |
| `consent_consenthistory` | id (auto) | user_id (FK), purpose_id (FK), previous_status, new_status, reason, changed_at | Immutable consent transition log |
| `consent_policyanalysis` | id (auto) | user_id (FK), policy_title, policy_text, overall_risk_score, risk_level, dark_patterns_json, clauses_json, analysis_mode | Saved AI/ML + LLM analysis reports |
| `audit_auditlog` | id (auto) | actor_id (FK), target_user_id (FK), actor_username, action, resource, status, details, ip_address, created_at | Append-only security and consent audit trail |

All foreign keys use Django's standard ON DELETE behaviour (CASCADE for user-scoped records, SET_NULL for audit actor references to preserve logs when users are deleted). The `seed_icm` management command populates 5 default consent purposes and 2 demo accounts.

# 6. Robustness

By robustness we mean that the system keeps working and keeps the data correct when something goes wrong or when inputs are unexpected. We handled this in four areas.

**Atomic consent transitions.** Every consent state change (grant, deny, withdraw) runs inside `transaction.atomic()` with `select_for_update()`. If the database fails mid-transaction, Django rolls back and no partial state (a ConsentRecord without its matching ConsentHistory or AuditLog) is saved. The `select_for_update()` lock prevents race conditions if two requests try to change the same consent at the same moment.

**Input validation.** Registration validates unique email (case-insensitive), password strength (minimum 8 characters, not entirely numeric, not too similar to username, not a common password). Login returns the same error message for wrong username and wrong password, so accounts cannot be guessed. The consent action view validates that the action is one of GRANT, DENY or WITHDRAW. The policy analyser requires at least 20 characters of input text.

**LLM failure handling.** If the Gemini or OpenAI API call times out (15-second limit), returns an HTTP error, or returns unparseable JSON, the system catches the exception and falls back to `_offline_heuristic_synthesis()`. The user sees the same analysis result with `analysis_mode: "ML + Heuristic Fallback"` and a note explaining the fallback. The ML classifier and dark-pattern detector always run regardless of LLM availability.

**ML edge cases.** The ML classifier handles empty or very short text by returning a minimum score. A policy with no clauses longer than 15 characters returns a default score of 20 (LOW). Risk score division by zero is avoided: `avg_score` defaults to 20.0 when no clauses are found. The `@lru_cache` on the classifier pipeline ensures it is trained exactly once and reused.

# 7. Error handling

Errors are handled at three levels. Django's middleware catches CSRF violations and returns 403. Each view validates its input before processing. Known failures have specific user-facing messages via Django's messages framework. Table 5 shows the main cases.

| Situation | Response | What happens |
|---|---|---|
| Unauthenticated access to protected page | Redirect to `/accounts/login/` | Django's `@login_required` redirects with `?next=` |
| USER accessing admin routes | HTTP 403 | `@role_required` returns Forbidden, logs `UNAUTHORIZED_ACCESS_ATTEMPT` |
| Wrong password on login | Form error (same message) | "Please enter a correct username and password"; `FAILED_LOGIN` audit logged |
| Duplicate email on registration | Form error | "An account with this email already exists" |
| Withdraw consent that is not GRANTED | Django message (error) | `ValueError` caught: "Only previously GRANTED consent can be withdrawn" |
| Invalid consent action | Django message (error) | "Invalid consent action submitted" |
| Policy text shorter than 20 characters | Django message (error) | "Please enter at least 20 characters of privacy policy text" |
| LLM API timeout or HTTP error | Silent fallback | Falls back to offline ML + heuristic synthesis; note shown in result |
| Non-existent purpose code in Permission Engine | DENIED decision | "Consent purpose 'xyz' does not exist"; logged to audit |
| Expired consent in Permission Engine | DENIED decision | "User consent has expired and must be renewed" |
| CSRF token missing or invalid | HTTP 403 | Django CsrfViewMiddleware rejects the request |

# 8. Testing

## 8.1 Approach

We used both pytest (with pytest-django) and Django's built-in test runner. The ML classifier and dark-pattern detector were tested first because they carry the most algorithmic logic and can be tested without the database. The consent lifecycle and Permission Engine integration tests create users and purposes in a test database and verify end-to-end behaviour. The security tests attempt unauthorised admin access and check that the audit log records the denial. Table 6 lists the test files.

| Test file | What it checks | Tests |
|---|---|---|
| `tests/test_engine.py` | Grant-then-verify permission, withdraw blocks access, NOT_DECIDED and DENIED block access, ML risk ranking, dark-pattern detection, offline LLM fallback and mocked Gemini | 6 |
| `accounts/tests.py` | Registration role enforcement (ADMIN spoofing blocked), failed login audit, USER blocked from all 4 admin routes with 403, admin can access dashboard | 4 |
| `consent/tests.py` | Grant-withdraw lifecycle with timestamps, withdrawal without prior grant raises ValueError, UI-to-DB integration (POST to view updates database), cross-user history isolation | 4 |
| `permission_engine/tests.py` | Full NOT_DECIDED/GRANTED/WITHDRAWN/DENIED permission cycle, ML score ranking (high > low risk), confirmshaming detection, offline fallback, mocked Gemini integration, PolicyAnalysis DB persistence | 6 |

## 8.2 Test evidence

We ran every suite on a clean SQLite test database. Table 7 is the record.

| Suite | Command | Result |
|---|---|---|
| Pytest (all files, 4 modules) | `python -m pytest -v` | 20 of 20 passed in 18.93 s |
| Django test runner | `python manage.py test` | 14 of 14 passed in 5.336 s, 0 issues |
| System check | `python manage.py check` | System check identified no issues (0 silenced) |

Both suites finished with no failed and no skipped tests. The pytest run includes all 6 tests from `tests/test_engine.py`, all 4 from `accounts/tests.py`, all 4 from `consent/tests.py` and all 6 from `permission_engine/tests.py`.

## 8.3 Use case: analysing a high-risk cookie banner

To check the AI/ML analyser on something that looks like a real manipulative cookie banner, we used the built-in high-risk sample policy "ShopFast MegaMart Cookie & Ad Consent" containing six clauses with pre-selected boxes, confirmshaming, data-broker sharing and indefinite retention. The analyser was run in offline mode (ML + Heuristic Fallback) to demonstrate that the system works without any API key. The results are shown below.

| Metric | Result |
|---|---|
| Overall risk score | 93 / 100 |
| Risk level | CRITICAL |
| Dark patterns detected | 6 |
| Clauses analysed | 6 |
| Recommended action | Reject / High Risk |
| Analysis mode | ML + Heuristic Fallback |
| Processing time | 28.6 ms |

The dark-pattern detector identified Pre-Selected Consent (checkboxes pre-selected by default), Confirmshaming ("No thanks, I hate saving money"), Asymmetric Friction (accept all in one click vs 140 toggles across 12 screens), and Third-Party Monetization (data brokers, indefinite retention). The clause-by-clause ML classification correctly flagged the data-broker sharing clause as HIGH_RISK_SHARING and the confirmshaming clause as DARK_PATTERN.

For comparison, the low-risk sample policy "OpenVault Privacy-First Policy" (email-only collection, no third parties, one-click withdrawal) scored 41/100 (MEDIUM) with zero dark patterns and a recommendation of "Review Carefully".

## 8.4 Measurable validation

Table 8 compares what we measured against the SRS requirements.

| Requirement | SRS description | Measured | Result |
|---|---|---|---|
| FR-01 | Registration shall validate input | Duplicate email rejected; role forced to USER even when ADMIN is submitted in POST | Pass |
| FR-02 | Login shall authenticate registered users | Valid credentials succeed; wrong password rejected; both log to AuditLog | Pass |
| FR-03 | ADMIN routes restricted | Regular USER gets 403 on all 4 admin routes; `UNAUTHORIZED_ACCESS_ATTEMPT` logged | Pass |
| FR-05, FR-06 | Grant and withdraw consent | Grant sets decided_at; withdraw sets withdrawn_at; both append ConsentHistory; both write AuditLog | Pass |
| FR-06 | Withdraw only from GRANTED | Attempting withdraw from DENIED raises ValueError; caught and messaged | Pass |
| FR-07 | Four consent statuses | NOT_DECIDED, GRANTED, DENIED, WITHDRAWN all tested in Permission Engine cycle | Pass |
| FR-08 | Consent history preserved | 2 ConsentHistory entries after grant + withdraw verified in test | Pass |
| FR-09 | Permission Engine | ALLOWED when GRANTED; DENIED when NOT_DECIDED, DENIED, WITHDRAWN; ML risk score attached | Pass |
| FR-10 | Audit logging | USER_REGISTERED, USER_LOGIN, FAILED_LOGIN, CONSENT_GRANTED, CONSENT_WITHDRAWN, PERMISSION_CHECK, UNAUTHORIZED_ACCESS_ATTEMPT all verified in audit table | Pass |
| NFR 4.1 | Secure authentication | Passwords hashed with PBKDF2; CSRF on all POST; HTTP-only cookies | Pass |
| NFR 4.4 | Audit integrity | AuditLog admin disables add/delete; append-only by design | Pass |
| AI/ML | ML risk ranking | High-risk policy scores higher than low-risk policy in automated test | Pass |
| AI/ML | Dark-pattern detection | Pre-Selected Consent and Confirmshaming correctly identified | Pass |
| AI/ML | LLM offline fallback | Offline mode returns valid structured analysis without API key | Pass |
| AI/ML | LLM Gemini integration | Mocked Gemini returns `Hybrid ML + Gemini LLM` mode with correct summary | Pass |
| Security | Cross-user isolation | User A cannot see User B's consent history (tested with assertNotContains) | Pass |

## 8.5 Requirement coverage

Every FR and NFR in the SRS has an automated test or measurement behind it. Table 9 shows the mapping.

| Requirement | Implemented in | Test evidence |
|---|---|---|
| FR-01, FR-02 | `accounts/forms.py`, `accounts/views.py` | `accounts/tests.py`: registration role lock, failed login audit |
| FR-03 | `accounts/decorators.py` | `accounts/tests.py`: 403 on all admin routes, audit logged |
| FR-04 to FR-08 | `consent/services.py`, `consent/views.py` | `consent/tests.py`: lifecycle, withdrawal guard, UI integration, cross-user isolation |
| FR-09 | `permission_engine/engine.py` | `tests/test_engine.py`, `permission_engine/tests.py`: full status cycle, ML context |
| FR-10 | `audit/services.py` | All test files: audit entries verified after every action |
| FR-11, FR-12 | `admin_panel/views.py` | `accounts/tests.py`: admin dashboard accessible |
| AI/ML (classifier) | `permission_engine/ml_analyzer.py` | `tests/test_engine.py`: risk ranking, dark-pattern detection |
| AI/ML (LLM) | `permission_engine/llm_analyzer.py` | `tests/test_engine.py`, `permission_engine/tests.py`: offline fallback, mocked Gemini |
| NFR Security | `accounts/decorators.py`, CSRF, PBKDF2 | `accounts/tests.py`, `consent/tests.py`: 403, isolation, failed login |

## 8.6 Demonstration steps

For the live demonstration we use the following order, which takes about ten minutes.

1. In the project directory, activate the virtual environment and run `python manage.py seed_icm` to populate the database, then start the server with `python manage.py runserver`.
2. Open `http://127.0.0.1:8000/` in the browser. Point out the landing page describing the four feature areas.
3. Log in as `demo_user` / `User@12345`. Open the Consent Dashboard. Grant consent for "Product Performance Analytics", deny consent for "Third-Party Partner Data Sharing", and withdraw the previously granted "Product Performance Analytics". Point out the status badges changing.
4. Open Consent History to show the timestamped transitions: NOT_DECIDED -> GRANTED -> WITHDRAWN.
5. Open the Permission Engine. Select "Third-Party Partner Data Sharing" and verify: the result shows DENIED with status DENIED and reason "User explicitly DENIED consent for this purpose."
6. Open the AI Policy Analyzer. Click "Load High-Risk Sample". Click "Analyze Risk & Dark Patterns" with provider set to "Offline ML + Heuristic Only". Point out the 93/100 CRITICAL score, the 6 dark-pattern findings with evidence quotes and recommendations, and the clause-by-clause ML classification table.
7. Open My Audit Logs to show that every login, consent decision, permission check and policy analysis is recorded with timestamps and IP addresses.
8. Log out. Log in as `admin` / `Admin@12345`. Open the Admin Dashboard. Point out the total users, consent counts, ML classifier CV accuracy, and recent activities. Open "All Records" and filter by status WITHDRAWN to show the user's withdrawal.
9. Log out. Log in again as `demo_user` and attempt to open `http://127.0.0.1:8000/admin-panel/dashboard/` directly in the URL bar. Point out the 403 Forbidden response.
10. In a terminal, run `python -m pytest -v` to show all 20 tests passing.

# 9. Limitations and conclusion

There are some things we would improve with more time. The ML classifier is trained on 40 labelled clauses, which is enough to demonstrate the concept and produce meaningful risk differentiation, but a production system would need hundreds or thousands of labelled examples and would benefit from a pre-trained language model fine-tuned on privacy policies. The 5-fold cross-validation accuracy of 42.5% reflects the small training set and the difficulty of distinguishing all four categories with limited data; in practice the probability-weighted scoring produces useful risk rankings even when the top-1 prediction is uncertain. The LLM integration uses Python's standard `urllib` without retry or rate-limiting, which is sufficient for a lab project but would need a proper HTTP client and backoff strategy in production.

The consent expiry feature (`expires_at`) is implemented in the Permission Engine but there is no UI to set it; this would be a simple addition. The system does not send email notifications on consent changes (listed as a future enhancement in the SRS). The SQLite database is suitable for development and demonstration but would need to be replaced with MySQL or PostgreSQL for multi-user production deployment. Finally, the dark-pattern detector uses regex rules which can be bypassed by rephrasing; a more robust approach would use an ML classifier trained specifically on dark-pattern taxonomies.

In summary, ICM covers all 12 functional requirements of the SRS (FR-01 to FR-12) and addresses all 6 non-functional requirement categories (security, usability, performance, reliability, maintainability, scalability). The parts that carry the most logic, the ML classifier, the dark-pattern detector, the Permission Engine and the consent lifecycle, are tested with 20 pytest tests and 14 Django tests, all passing. The hybrid ML + LLM architecture demonstrates a practical integration of classical machine learning, NLP pattern detection and cloud LLM summarisation, with a graceful offline fallback that works without any API key or internet connection, which was the main technical goal of the project.

## Appendix A. Running the project

1. Install Python 3.11 or newer from python.org. Check "Add python.exe to PATH" during installation.
2. Open a terminal in the project directory and create a virtual environment:
   `python -m venv .venv` then `.venv\Scripts\activate.bat` (cmd) or `.\.venv\Scripts\Activate.ps1` (PowerShell).
3. Install dependencies: `pip install -r requirements.txt`.
4. Initialise the database and seed demo data: `python manage.py makemigrations`, `python manage.py migrate`, `python manage.py seed_icm`.
5. (Optional) Set a Gemini API key: `set GEMINI_API_KEY=your-key` (cmd). The analyser works offline without it.
6. Start the server: `python manage.py runserver`. Open `http://127.0.0.1:8000/`.
7. Run the tests: `python -m pytest -v` (20 tests) and `python manage.py test` (14 tests).
8. Demo accounts: `demo_user` / `User@12345` (USER role), `admin` / `Admin@12345` (ADMIN role).
