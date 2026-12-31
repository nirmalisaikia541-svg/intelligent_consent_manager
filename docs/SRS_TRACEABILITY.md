# SRS Traceability Matrix & Architecture Overview

## 1. Functional Requirements Mapping

| SRS ID | Requirement | Module / Implementation |
|---|---|---|
| **FR-01** | User Registration & Validation | `accounts/forms.py` (`UserRegistrationForm`), `accounts/views.py` (`register_view`) |
| **FR-02** | User Login | `accounts/forms.py` (`UserLoginForm`), `accounts/views.py` (`login_view`) |
| **FR-03** | Role-Based Access (`USER`, `ADMIN`) | `accounts/models.py` (`User.Role`), `accounts/decorators.py` (`@role_required("ADMIN")`) |
| **FR-04** | View Consent Purposes | `consent/models.py` (`ConsentPurpose`), `consent/views.py` (`dashboard_view`) |
| **FR-05** | Grant Consent with Timestamp | `consent/services.py` (`grant_consent`) |
| **FR-06** | Withdraw Consent with Timestamp | `consent/services.py` (`withdraw_consent`) |
| **FR-07** | Consent Status (`GRANTED`, `DENIED`, `WITHDRAWN`, `NOT DECIDED`) | `consent/models.py` (`ConsentRecord.Status`) |
| **FR-08** | Consent History | `consent/models.py` (`ConsentHistory`), `consent/views.py` (`consent_history_view`) |
| **FR-09** | Permission Engine (+ ML Risk Context) | `permission_engine/engine.py` (`verify_permission`), `permission_engine/ml_analyzer.py` |
| **FR-10** | Audit Logging | `audit/models.py` (`AuditLog`), `audit/services.py` (`log_audit_event`) |
| **FR-11** | Admin Dashboard | `admin_panel/views.py` (`admin_dashboard_view`) |
| **FR-12** | View Consent Records | `admin_panel/views.py` (`view_consent_records_view`) |

## 2. System Architecture Diagram

```mermaid
flowchart LR
    U["User / Admin Browser (HTML + CSS)"] --> AUTH["Authentication Module (accounts)"]
    U --> CONS["Consent Module (consent)"]
    U --> PERM["Permission & AI/ML Engine (permission_engine)"]
    U --> ADM["Admin Module (admin_panel)"]

    PERM --> ML["scikit-learn TF-IDF + LogisticRegression"]
    PERM --> LLM["Optional Gemini / OpenAI REST API + Offline Fallback"]
    AUTH --> AUDIT["Audit Module (audit)"]
    CONS --> AUDIT
    PERM --> AUDIT
    ADM --> AUDIT

    AUTH --> DB[("SQLite Database")]
    CONS --> DB
    AUDIT --> DB
```
