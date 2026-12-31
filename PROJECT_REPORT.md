# Software Engineering Lab Project Report
## Intelligent Consent Manager (ICM) — Version 1.0

**Prepared By:**
- Mohibur Rahman (`CSM25019`)
- Nirmali Saikia (`CSM25063`)
- Mrinabh Baruah (`CSM25018`)

**Technology Stack:** Python, Django, HTML/CSS, SQLite, scikit-learn (TF-IDF + Logistic Regression), Hybrid LLM Integration (Google Gemini / OpenAI REST API + Offline Heuristic Fallback), pytest

---

## 1. Problem Statement & Commercial Need

### 1.1 Problem Statement
Modern organizations collect personal information for multiple purposes such as authentication, analytics, marketing, third-party sharing, and AI training. In practice, users frequently lack transparency and control over:
- What personal data is being collected
- Why each category of data is being used
- Whether they have granted or denied permission
- How to withdraw previously granted consent
- When consent decisions were made or changed

At the same time, privacy notices and cookie banners often use dense legal wording or manipulative **dark patterns** (pre-selected boxes, confirmshaming, asymmetric opt-out friction) that obscure real privacy risks.

### 1.2 Solution Overview
The **Intelligent Consent Manager (ICM)** is a centralized, web-based privacy and consent governance platform that connects users, data-requesting applications, and administrators. It enforces explicit consent tracking (`GRANTED`, `DENIED`, `WITHDRAWN`, `NOT DECIDED`), verifies data-use requests automatically via a **Permission Engine**, preserves an immutable audit trail, and integrates **Machine Learning + LLM analysis** to score privacy policies and detect dark patterns in plain English.

### 1.3 Commercial Need & SaaS Potential
Regulatory frameworks (such as GDPR and India's DPDP Act) require verifiable, auditable consent before processing personal data. ICM addresses a direct commercial need as a **Privacy Management SaaS** platform for:
- Universities, schools, and research institutions handling student/participant consent
- Healthcare organizations and HR departments managing sensitive personal records
- E-commerce businesses and SaaS startups requiring auditable consent verification APIs and dark-pattern compliance checks

---

## 2. Functional & Non-Functional Requirements

### 2.1 Functional Requirements (SRS Section 3)

| ID | Requirement | Implementation Module |
|---|---|---|
| **FR-01** | **User Registration:** Create validated user accounts with unique email and password checks. | `accounts/forms.py`, `accounts/views.py` |
| **FR-02** | **User Login:** Authenticate registered `USER` and `ADMIN` accounts securely. | `accounts/views.py` |
| **FR-03** | **Role-Based Access:** Separate `USER` and `ADMIN` roles; block unauthorized admin access. | `accounts/models.py`, `accounts/decorators.py` |
| **FR-04** | **View Consent Purposes:** Display active data-use purposes, categories, retention, and risk level. | `consent/views.py` |
| **FR-05** | **Grant Consent:** Allow users to grant consent and record decision timestamp. | `consent/services.py` (`grant_consent`) |
| **FR-06** | **Withdraw Consent:** Allow users to withdraw previously `GRANTED` consent with withdrawal timestamp. | `consent/services.py` (`withdraw_consent`) |
| **FR-07** | **Consent Status:** Track explicit statuses: `GRANTED`, `DENIED`, `WITHDRAWN`, `NOT DECIDED`. | `consent/models.py` (`ConsentRecord.Status`) |
| **FR-08** | **Consent History:** Display immutable chronological log of consent changes. | `consent/models.py` (`ConsentHistory`) |
| **FR-09** | **Permission Engine:** Automatically determine whether a data-use request is allowed (+ ML context check). | `permission_engine/engine.py` |
| **FR-10** | **Audit Logging:** Record logins, failed attempts, consent changes, policy analyses, and permission checks. | `audit/models.py`, `audit/services.py` |
| **FR-11** | **Admin Dashboard:** Show total users, records, granted/withdrawn/denied counts, ML metrics, and recent logs. | `admin_panel/views.py` |
| **FR-12** | **View Consent Records:** Allow administrators to inspect and filter all user consent records. | `admin_panel/views.py` |

### 2.2 Non-Functional Requirements (SRS Section 4)
- **Security:** PBKDF2 password hashing, CSRF protection on all state-changing `POST` endpoints, HTTP-only session/CSRF cookies, self-registration locked to `USER` role, user-scoped queries, and `@role_required("ADMIN")` enforcement.
- **Usability:** Clean responsive HTML/CSS interface with color-coded status badges and plain-English AI policy summaries.
- **Performance:** Lightweight SQLite queries and cached in-memory `scikit-learn` pipeline (`@lru_cache`).
- **Reliability:** Atomic database transactions (`transaction.atomic()`) updating `ConsentRecord`, `ConsentHistory`, and `AuditLog` together; append-only audit logs protected against deletion in Django admin.
- **Maintainability:** Modular Django architecture split into 5 independent apps (`accounts`, `consent`, `permission_engine`, `audit`, `admin_panel`).
- **Scalability:** Standard Django ORM allows seamless migration from SQLite (`db.sqlite3`) to MySQL or PostgreSQL in production.

---

## 3. ASCII System Architecture Diagram

```text
+-----------------------------------------------------------------------------+
|                        USER / ADMIN WEB BROWSER                             |
|                     (HTML Templates + Static CSS UI)                        |
+--------------------------------------+--------------------------------------+
                                       | HTTP / HTTPS (CSRF + Session Cookies)
                                       v
+-----------------------------------------------------------------------------+
|                      DJANGO URL ROUTER & RBAC LAYER                         |
|           (icm_project/urls.py, @login_required, @role_required)            |
+-------+------------------+-------------------+-------------------+----------+
        |                  |                   |                   |
        v                  v                   v                   v
+---------------+  +---------------+  +------------------+  +-----------------+
| Authentication|  | Consent       |  | Permission &     |  | Admin Panel     |
| Module        |  | Module        |  | AI/ML Engine     |  | Module          |
| (accounts)    |  | (consent)     |  | (permission_     |  | (admin_panel)   |
|               |  |               |  |  engine)         |  |                 |
| - Register    |  | - Purposes    |  | - verify_        |  | - Metrics       |
| - Login/Out   |  | - Grant/Deny  |  |   permission()   |  | - Purpose CRUD  |
| - USER/ADMIN  |  | - Withdraw    |  | - TF-IDF + LR ML |  | - Filter        |
|               |  | - History     |  | - Dark Patterns  |  |   Records       |
+-------+-------+  +-------+-------+  | - Gemini/OpenAI  |  +--------+--------+
        |                  |          |   + Fallback     |           |
        |                  |          +--------+---------+           |
        |                  |                   |                     |
        +------------------+-------------------+---------------------+
                           |
                           v
                +---------------------+
                |    Audit Module     |
                |       (audit)       |
                | - Append-only logs  |
                +----------+----------+
                           |
                           v
+-----------------------------------------------------------------------------+
|                       SQLITE DATABASE (db.sqlite3)                          |
|  accounts_user | consent_consentpurpose | consent_consentrecord             |
|  consent_consenthistory | consent_policyanalysis | audit_auditlog           |
+-----------------------------------------------------------------------------+
```

---

## 4. Data Design

### 4.1 Entity-Relationship Overview (ASCII)

```text
+--------------------+       1:N       +-------------------------+
|   accounts_user    |---------------->|  consent_consentrecord  |
|--------------------|                 |-------------------------|
| id (PK)            |                 | id (PK)                 |
| username           |                 | user_id (FK)            |
| email              |                 | purpose_id (FK)         |
| password (hashed)  |                 | status                  |
| role (USER/ADMIN)  |                 | decided_at              |
| organization       |                 | withdrawn_at            |
+---------+----------+                 | expires_at              |
          |                            +------------+------------+
          | 1:N                                     | N:1
          v                                         v
+--------------------+                 +-------------------------+
|   audit_auditlog   |                 | consent_consentpurpose  |
|--------------------|                 |-------------------------|
| id (PK)            |                 | id (PK)                 |
| actor_id (FK)      |                 | code (unique slug)      |
| target_user_id(FK) |                 | title, description      |
| action, resource   |                 | data_category           |
| status, details    |                 | retention_period        |
| ip_address         |                 | risk_level              |
| created_at         |                 | is_mandatory, is_active |
+--------------------+                 +------------+------------+
                                                    | 1:N
                                                    v
+--------------------+       1:N       +-------------------------+
| accounts_user      |---------------->| consent_consenthistory  |
+--------------------+                 |-------------------------|
          |                            | id (PK)                 |
          | 1:N                        | user_id (FK)            |
          v                            | purpose_id (FK)         |
+--------------------------+           | previous_status         |
| consent_policyanalysis   |           | new_status              |
|--------------------------|           | reason, changed_at      |
| id (PK), user_id (FK)    |           +-------------------------+
| policy_title, policy_text|
| overall_risk_score       |
| risk_level, summary      |
| dark_patterns_json       |
| clauses_json             |
| analysis_mode            |
+--------------------------+
```

### 4.2 Core Table Definitions
1. **`accounts_user`**: Stores credentials, `role` (`USER` / `ADMIN`), and `organization`.
2. **`consent_consentpurpose`**: Stores data-use purposes (`code`, `title`, `description`, `data_category`, `retention_period`, `risk_level`, `is_active`).
3. **`consent_consentrecord`**: Enforces unique `(user, purpose)` constraint with statuses `GRANTED`, `DENIED`, `WITHDRAWN`, `NOT_DECIDED`.
4. **`consent_consenthistory`**: Stores immutable transitions (`previous_status` -> `new_status`, `reason`, `changed_at`).
5. **`consent_policyanalysis`**: Stores AI/ML + LLM policy risk reports (`overall_risk_score`, `dark_patterns_json`, `clauses_json`, `analysis_mode`).
6. **`audit_auditlog`**: Records security, consent, and permission verification events (`actor_username`, `action`, `resource`, `status`, `ip_address`, `created_at`).

---

## 5. Test Case Validation Table

| Test ID | Test Case | Category | Input / Precondition | Expected Outcome | Test File / Function |
|---|---|---|---|---|---|
| **TC-01** | User Registration & Role Lock | Unit / Security | POST `/accounts/register/` with valid details + spoofed `role=ADMIN` | Account created with `role=USER`; `USER_REGISTERED` audit log written | `accounts/tests.py` (`test_user_registration_validates_and_enforces_user_role`) |
| **TC-02** | Invalid Login Audit | Security | POST `/accounts/login/` with wrong password | Login rejected; `FAILED_LOGIN` audit entry recorded | `accounts/tests.py` (`test_invalid_login_logs_failed_attempt`) |
| **TC-03** | Unauthorized Admin Access | Security | Logged-in `USER` requests `/admin-panel/dashboard/` | HTTP `403 Forbidden`; `UNAUTHORIZED_ACCESS_ATTEMPT` logged | `accounts/tests.py` (`test_security_regular_user_blocked_from_admin_panel`) |
| **TC-04** | Grant Consent & Verify Allowed | Unit / Integration | User grants `service_analytics`, then calls `verify_permission()` | `decision.allowed == True`, status `GRANTED`, `PERMISSION_CHECK` logged | `tests/test_engine.py` (`test_grant_consent_allows_permission_and_logs_audit`) |
| **TC-05** | Withdraw Consent Blocks Access | Unit / Integration | User grants then withdraws consent for `service_analytics` | `withdrawn_at` set; `verify_permission()` returns `allowed == False` (`WITHDRAWN`) | `tests/test_engine.py` (`test_withdraw_consent_blocks_permission`) |
| **TC-06** | Default & Denied States Block Access | Unit | Purpose is `NOT_DECIDED` and then explicitly `DENIED` | Both states return `decision.allowed == False` | `tests/test_engine.py` (`test_not_decided_and_denied_consent_block_permission`) |
| **TC-07** | Withdrawal Without Grant Rejected | Unit | User has `DENIED` consent and attempts `withdraw_consent()` | Raises `ValueError("Only previously GRANTED consent can be withdrawn.")` | `consent/tests.py` (`test_cannot_withdraw_without_prior_grant`) |
| **TC-08** | Cross-User History Isolation | Security | User B creates consent note; User A opens `/consent/history/` | HTTP `200`; User B's note is not visible to User A | `consent/tests.py` (`test_security_user_cannot_see_another_users_history`) |
| **TC-09** | ML Policy Risk Ranking | Unit (AI/ML) | Compare privacy-first policy vs third-party data-broker policy | High-risk policy gets higher numeric score and `HIGH`/`CRITICAL` level | `tests/test_engine.py` (`test_ml_classifier_ranks_high_risk_policy_above_low_risk`) |
| **TC-10** | Dark-Pattern Detection | Unit (AI/ML) | Analyze banner with pre-selected boxes & confirmshaming | Flags `Pre-Selected Consent` and `Confirmshaming` | `tests/test_engine.py` (`test_dark_pattern_detector_flags_manipulative_consent_tactics`) |
| **TC-11** | Hybrid LLM & Offline Fallback | Unit (LLM) | Run `analyze_policy_hybrid()` in `offline` mode & mocked Gemini | Returns `ML + Heuristic Fallback` offline and `Hybrid ML + Gemini LLM` with API | `tests/test_engine.py` (`test_hybrid_analyzer_offline_fallback_and_mocked_gemini`) |
| **TC-12** | Admin Dashboard Metrics | Integration | `ADMIN` user opens `/admin-panel/dashboard/` | HTTP `200` displaying user, consent, ML CV accuracy, and audit metrics | `accounts/tests.py` (`test_admin_can_access_admin_dashboard`) |
