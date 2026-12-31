"""Classical ML risk classifier and dark-pattern detector for Intelligent Consent Manager."""

from dataclasses import dataclass, asdict
from functools import lru_cache
import re
from typing import Dict, List, Tuple

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.pipeline import Pipeline


RISK_WEIGHTS: Dict[str, int] = {
    "LOW_RISK": 15,
    "MODERATE_ANALYTICS": 45,
    "HIGH_RISK_SHARING": 85,
    "DARK_PATTERN": 92,
}

CATEGORY_LABELS: Dict[str, str] = {
    "LOW_RISK": "Low Risk / Essential",
    "MODERATE_ANALYTICS": "Moderate Risk / Analytics",
    "HIGH_RISK_SHARING": "High Risk / Data Sharing",
    "DARK_PATTERN": "Dark Pattern / Manipulative",
}

# Curated domain dataset covering privacy policies, cookie banners, and consent requests.
TRAINING_CLAUSES: List[Tuple[str, str]] = [
    # LOW_RISK
    ("We use strictly necessary session cookies solely to authenticate your login and protect against CSRF attacks.", "LOW_RISK"),
    ("Your password is salted and hashed, and we never sell or rent your personal data to third parties.", "LOW_RISK"),
    ("You may export or permanently delete your account data at any time from your privacy dashboard.", "LOW_RISK"),
    ("We retain authentication logs for 30 days strictly for security monitoring and fraud prevention.", "LOW_RISK"),
    ("Data is encrypted in transit using TLS and encrypted at rest within your selected region.", "LOW_RISK"),
    ("Rejecting optional cookies will not degrade access to core account and document features.", "LOW_RISK"),
    ("We collect only the minimum email and username required to deliver the requested service.", "LOW_RISK"),
    ("You can withdraw your consent for any optional purpose with a single click at any time.", "LOW_RISK"),
    ("Essential cookies are deleted automatically when you close your browser or sign out.", "LOW_RISK"),
    ("No third-party advertising trackers or cross-site beacons are loaded on this platform.", "LOW_RISK"),

    # MODERATE_ANALYTICS
    ("We collect anonymized page load timings and crash diagnostics to improve software stability.", "MODERATE_ANALYTICS"),
    ("Aggregated usage telemetry helps our engineering team understand which features are used most.", "MODERATE_ANALYTICS"),
    ("With your permission, we send product survey emails and release notes once per month.", "MODERATE_ANALYTICS"),
    ("First-party analytics cookies store a temporary session identifier for 12 months.", "MODERATE_ANALYTICS"),
    ("We use cloud infrastructure providers as data processors strictly under signed data processing agreements.", "MODERATE_ANALYTICS"),
    ("Optional feedback logs may be reviewed by support engineers to troubleshoot reported bugs.", "MODERATE_ANALYTICS"),
    ("Location city derived from IP address is used to select the nearest server and localize currency.", "MODERATE_ANALYTICS"),
    ("We retain customer support transcripts for 18 months to maintain service quality.", "MODERATE_ANALYTICS"),
    ("You may opt out of usage telemetry and promotional newsletters in your account settings.", "MODERATE_ANALYTICS"),
    ("Device operating system and browser version are recorded to ensure UI compatibility.", "MODERATE_ANALYTICS"),

    # HIGH_RISK_SHARING
    ("We share your personal identifiers, purchase history, and browsing profile with third-party data brokers and ad networks.", "HIGH_RISK_SHARING"),
    ("Information collected may be combined with external credit, demographic, and social media profiles for targeted advertising.", "HIGH_RISK_SHARING"),
    ("We may sell or monetize your behavioral, precise geolocation, and device fingerprint data to commercial partners.", "HIGH_RISK_SHARING"),
    ("Your voice recordings, photos, and chat logs may be retained indefinitely to train commercial AI models.", "HIGH_RISK_SHARING"),
    ("We track your activity across external websites, mobile apps, and offline retail partners using persistent identifiers.", "HIGH_RISK_SHARING"),
    ("Personal data may be transferred to affiliates in jurisdictions without equivalent privacy protections.", "HIGH_RISK_SHARING"),
    ("We reserve the right to share biometric identifiers and health insights with marketing affiliates.", "HIGH_RISK_SHARING"),
    ("Deleting your account does not remove copies already distributed to third-party advertising partners.", "HIGH_RISK_SHARING"),
    ("By using this service, you waive your right to participate in class-action privacy disputes through mandatory arbitration.", "HIGH_RISK_SHARING"),
    ("We retain all behavioral telemetry and contact lists permanently even after account closure.", "HIGH_RISK_SHARING"),

    # DARK_PATTERN
    ("Marketing and third-party ad sharing checkboxes are pre-selected by default unless you manually uncheck every partner.", "DARK_PATTERN"),
    ("No thanks, I hate saving money and prefer paying full price without personalized deals.", "DARK_PATTERN"),
    ("By continuing to browse or scrolling down this page, you automatically consent to all tracking cookies.", "DARK_PATTERN"),
    ("To opt out of data sharing, you must print, sign, and mail a notarized physical letter within 7 days.", "DARK_PATTERN"),
    ("Accept all cookies in one click, or manage 140 individual vendor toggles across 12 separate screens.", "DARK_PATTERN"),
    ("If you refuse advertising tracking, you will be blocked from viewing basic account settings.", "DARK_PATTERN"),
    ("Opt-out links are disabled during promotional periods and consent resets every 24 hours until accepted.", "DARK_PATTERN"),
    ("Click Accept All to continue; rejecting requires disabling cookies manually in browser developer settings.", "DARK_PATTERN"),
    ("Disabling personalized tracking means you do not care about supporting free access for our community.", "DARK_PATTERN"),
    ("Consent to marketing emails is bundled as a mandatory condition of creating a standard user account.", "DARK_PATTERN"),
]


DARK_PATTERN_RULES = [
    {
        "pattern_name": "Pre-Selected Consent",
        "severity": "HIGH",
        "regex": r"\b(pre-?selected|checked by default|opted in automatically|automatically consent|by continuing to (browse|use|scroll))\b",
        "explanation": "Consent is assumed or pre-checked without an explicit affirmative opt-in.",
        "recommendation": "Require explicit, unchecked opt-in toggles for every non-essential purpose.",
    },
    {
        "pattern_name": "Confirmshaming",
        "severity": "MEDIUM",
        "regex": r"\b(no thanks,?\s*i (hate|don't want|prefer paying|do not care)|prefer full price|don't care about)\b",
        "explanation": "Uses guilt-inducing or manipulative phrasing to discourage users from declining.",
        "recommendation": "Use neutral, respectful labels such as 'Decline optional cookies'.",
    },
    {
        "pattern_name": "Asymmetric Friction / Obstruction",
        "severity": "HIGH",
        "regex": r"\b(140 individual|separate screens|mail a notarized|physical letter|one click.*manage|disabling cookies manually)\b",
        "explanation": "Makes accepting effortless while turning rejection or withdrawal into a multi-step hurdle.",
        "recommendation": "Provide a one-click 'Reject All' button symmetric to 'Accept All'.",
    },
    {
        "pattern_name": "Forced Bundling / Cookie Wall",
        "severity": "HIGH",
        "regex": r"\b(mandatory condition of creating|blocked from viewing|must accept all|cannot use.*unless you accept)\b",
        "explanation": "Forces users to accept non-essential tracking or marketing to access core functionality.",
        "recommendation": "Decouple optional marketing/tracking consent from core service access.",
    },
    {
        "pattern_name": "Third-Party Monetization & Indefinite Retention",
        "severity": "HIGH",
        "regex": r"\b(sell (your|or monetize)|data brokers|retained indefinitely|permanently even after|waive your right)\b",
        "explanation": "Signals high privacy exposure through data monetization, indefinite storage, or rights waivers.",
        "recommendation": "Avoid sharing with data brokers and enforce finite, transparent retention periods.",
    },
]


@dataclass
class DarkPatternFinding:
    pattern_name: str
    severity: str
    evidence_quote: str
    explanation: str
    recommendation: str

    def to_dict(self) -> Dict:
        return asdict(self)


@dataclass
class ClauseAssessment:
    text: str
    category: str
    category_label: str
    risk_score: int
    confidence: float

    def to_dict(self) -> Dict:
        return asdict(self)


@lru_cache(maxsize=1)
def get_classifier_pipeline() -> Pipeline:
    """Train and cache the TF-IDF + LogisticRegression clause risk classifier."""
    texts = [text for text, _ in TRAINING_CLAUSES]
    labels = [label for _, label in TRAINING_CLAUSES]

    pipeline = Pipeline(
        [
            ("tfidf", TfidfVectorizer(ngram_range=(1, 2), lowercase=True, stop_words="english")),
            ("clf", LogisticRegression(max_iter=600, random_state=42, C=2.5)),
        ]
    )
    pipeline.fit(texts, labels)
    return pipeline


@lru_cache(maxsize=1)
def get_model_metrics() -> Dict:
    """Return cross-validated accuracy and dataset summary for the ML classifier."""
    texts = [text for text, _ in TRAINING_CLAUSES]
    labels = [label for _, label in TRAINING_CLAUSES]
    pipeline = Pipeline(
        [
            ("tfidf", TfidfVectorizer(ngram_range=(1, 2), lowercase=True, stop_words="english")),
            ("clf", LogisticRegression(max_iter=600, random_state=42, C=2.5)),
        ]
    )
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    scores = cross_val_score(pipeline, texts, labels, cv=cv, scoring="accuracy")
    class_counts: Dict[str, int] = {}
    for label in labels:
        class_counts[label] = class_counts.get(label, 0) + 1
    return {
        "algorithm": "TF-IDF (1-2 ngrams) + Logistic Regression",
        "training_samples": len(TRAINING_CLAUSES),
        "cv_folds": 5,
        "cv_accuracy_pct": round(float(np.mean(scores) * 100), 1),
        "class_counts": class_counts,
    }


def split_clauses(text: str) -> List[str]:
    """Split raw policy or consent text into clean sentences/clauses."""
    normalized = re.sub(r"\s+", " ", (text or "").strip())
    if not normalized:
        return []
    raw_parts = re.split(r"(?<=[.!?;])\s+|\n+", normalized)
    clauses = [part.strip() for part in raw_parts if len(part.strip()) >= 15]
    if not clauses and normalized:
        clauses = [normalized]
    return clauses[:40]


def detect_dark_patterns(text: str) -> List[DarkPatternFinding]:
    """Identify manipulative consent patterns using regex rules over sentence windows."""
    clauses = split_clauses(text) or ([text] if text.strip() else [])
    findings: List[DarkPatternFinding] = []
    seen = set()

    for clause in clauses:
        for rule in DARK_PATTERN_RULES:
            match = re.search(rule["regex"], clause, flags=re.IGNORECASE)
            if match:
                key = (rule["pattern_name"], clause[:60])
                if key in seen:
                    continue
                seen.add(key)
                findings.append(
                    DarkPatternFinding(
                        pattern_name=rule["pattern_name"],
                        severity=rule["severity"],
                        evidence_quote=clause[:220],
                        explanation=rule["explanation"],
                        recommendation=rule["recommendation"],
                    )
                )
    return findings


def classify_clause(clause: str) -> ClauseAssessment:
    """Predict risk category and probability-weighted score for a single clause."""
    pipeline = get_classifier_pipeline()
    probs = pipeline.predict_proba([clause])[0]
    classes = list(pipeline.classes_)
    best_idx = int(np.argmax(probs))
    predicted_cat = classes[best_idx]
    confidence = float(probs[best_idx])

    weighted_score = sum(
        float(prob) * RISK_WEIGHTS.get(cls, 50)
        for cls, prob in zip(classes, probs)
    )
    return ClauseAssessment(
        text=clause,
        category=predicted_cat,
        category_label=CATEGORY_LABELS.get(predicted_cat, predicted_cat),
        risk_score=int(round(weighted_score)),
        confidence=round(confidence, 3),
    )


def score_to_risk_level(score: int) -> str:
    """Map numeric 0-100 risk score to human-readable risk level."""
    if score >= 75:
        return "CRITICAL"
    if score >= 55:
        return "HIGH"
    if score >= 32:
        return "MEDIUM"
    return "LOW"


def analyze_policy_ml(policy_title: str, policy_text: str) -> Dict:
    """Run classical ML clause classification + dark-pattern detection on policy text."""
    clauses = split_clauses(policy_text)
    assessments = [classify_clause(clause) for clause in clauses]
    dark_patterns = detect_dark_patterns(policy_text)

    if assessments:
        avg_score = sum(a.risk_score for a in assessments) / len(assessments)
        peak_score = max(a.risk_score for a in assessments)
        # Weight peak risk + dark pattern penalty so severe clauses aren't diluted by boilerplate.
        base_score = 0.55 * avg_score + 0.45 * peak_score
    else:
        base_score = 20.0

    dp_penalty = min(20.0, len(dark_patterns) * 7.0)
    overall_score = int(min(100, max(0, round(base_score + dp_penalty))))
    risk_level = score_to_risk_level(overall_score)

    return {
        "policy_title": policy_title.strip() or "Untitled Policy",
        "overall_risk_score": overall_score,
        "risk_level": risk_level,
        "dark_patterns": [dp.to_dict() for dp in dark_patterns],
        "clauses": [a.to_dict() for a in assessments],
    }
