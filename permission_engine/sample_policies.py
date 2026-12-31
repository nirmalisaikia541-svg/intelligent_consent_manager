"""Built-in sample privacy policies for demonstrating the AI/ML + LLM analyzer."""

SAMPLE_POLICIES = {
    "high_risk": {
        "title": "ShopFast MegaMart Cookie & Ad Consent",
        "text": (
            "Marketing and third-party ad sharing checkboxes are pre-selected by default unless you manually uncheck every partner. "
            "We share your personal identifiers, purchase history, and browsing profile with third-party data brokers and ad networks. "
            "By continuing to browse or scrolling down this page, you automatically consent to all tracking cookies. "
            "Accept all cookies in one click, or manage 140 individual vendor toggles across 12 separate screens. "
            "No thanks, I hate saving money and prefer paying full price without personalized deals. "
            "Your behavioral data may be retained indefinitely even after account closure."
        ),
    },
    "moderate": {
        "title": "CloudNotes SaaS Privacy Notice",
        "text": (
            "We use strictly necessary session cookies solely to authenticate your login and protect against CSRF attacks. "
            "We collect anonymized page load timings and crash diagnostics to improve software stability. "
            "We use cloud infrastructure providers as data processors strictly under signed data processing agreements. "
            "You may opt out of usage telemetry and promotional newsletters in your account settings."
        ),
    },
    "low_risk": {
        "title": "OpenVault Privacy-First Policy",
        "text": (
            "We collect only the minimum email and username required to deliver the requested service. "
            "Your password is salted and hashed, and we never sell or rent your personal data to third parties. "
            "No third-party advertising trackers or cross-site beacons are loaded on this platform. "
            "You may export or permanently delete your account data at any time from your privacy dashboard. "
            "You can withdraw your consent for any optional purpose with a single click at any time."
        ),
    },
}
