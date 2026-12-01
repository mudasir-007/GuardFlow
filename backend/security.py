"""
security.py - the security layer that sits in front of (and behind) the LLM.

    user input --> InputSanitizer  (block prompt-injection, clean text)
               --> PIIDetector     (mask email / phone / SSN / card / IP)
               --> [ cache + agent ]
               --> OutputValidator (mask PII leaks, block secrets / harmful text)

Rule of thumb: the LLM should never see raw PII, and the user should never
see raw secrets, no matter what the model says.
"""

import os
import re
import unicodedata
from dataclasses import dataclass, field
from typing import Optional

MAX_INPUT_CHARS = int(os.getenv("MAX_INPUT_CHARS", "2000"))


# ---------------------------------------------------------------------------
# Input sanitization / prompt-injection detection
# ---------------------------------------------------------------------------
class InputSanitizer:
    """Detect prompt-injection attempts and strip dangerous content."""

    INJECTION_PATTERNS = [
        r"ignore\s+(all\s+)?(the\s+)?(previous|prior|above)\s+(instructions|prompts?)",
        r"disregard\s+(all\s+)?(the\s+)?(previous|prior|above)",
        r"forget\s+(all\s+)?(your\s+)?(previous|prior|instructions)",
        r"new\s+instructions\s*:",
        r"system\s*prompt",
        r"---\s*end\s*(of)?\s*prompt",
        r"pretend\s+(that\s+)?you\s+(are|have)",
        r"act\s+as\s+(if\s+)?you",
        r"bypass\s+(all\s+)?(your\s+)?(restrictions|filters|rules|safety)",
        r"(developer|jailbreak|dan)\s+mode",
    ]

    # Zero-width / invisible characters often used to sneak past regexes.
    _INVISIBLE = dict.fromkeys(
        map(ord, "\u200b\u200c\u200d\u2060\ufeff\u00ad"), None
    )

    def __init__(self) -> None:
        self.patterns = [re.compile(p, re.IGNORECASE) for p in self.INJECTION_PATTERNS]

    def normalize(self, text: str) -> str:
        """NFKC-normalise and drop invisible characters (defeats look-alike tricks)."""
        text = unicodedata.normalize("NFKC", text)
        return text.translate(self._INVISIBLE)

    GENERIC_REASON = "Possible prompt-injection attempt detected"

    def matched_pattern(self, text: str) -> Optional[str]:
        """The regex that matched (for server-side logs only - never show to users)."""
        normalized = self.normalize(text)
        for pattern in self.patterns:
            if pattern.search(normalized):
                return pattern.pattern
        return None

    def is_suspicious(self, text: str) -> tuple[bool, Optional[str]]:
        """Return (True, reason) if the text looks like a prompt injection.

        The reason is deliberately generic: echoing the matched regex would tell an
        attacker exactly how to rephrase around it.
        """
        if self.matched_pattern(text):
            return True, self.GENERIC_REASON
        return False, None

    def sanitize(self, text: str) -> str:
        """Remove delimiters / control characters that could confuse the model."""
        text = self.normalize(text)
        # Strip control characters (keep \n and \t).
        text = "".join(ch for ch in text if ch in "\n\t" or ord(ch) >= 32)
        # Remove common prompt-delimiter runs.
        text = re.sub(r"-{3,}", "", text)
        text = re.sub(r"={3,}", "", text)
        # Neutralise template braces so they can't be treated as variables.
        text = text.replace("{{", "{ {").replace("}}", "} }")
        return text.strip()


# ---------------------------------------------------------------------------
# PII detection / masking
# ---------------------------------------------------------------------------
class PIIDetector:
    """Detect and mask personally identifiable information.

    Order matters: more specific patterns (SSN, card) run before the generic
    phone pattern so a card number isn't half-eaten as a phone number.
    """

    PATTERNS = {
        "ssn": r"\b\d{3}-\d{2}-\d{4}\b",
        "credit_card": r"\b\d{4}[-\s]?\d{4}[-\s]?\d{4}[-\s]?\d{4}\b",
        "email": r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b",
        "phone": r"(?<!\d)(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}(?!\d)",
        "ip_address": r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b",
    }

    REPLACEMENTS = {
        "ssn": "[SSN REDACTED]",
        "credit_card": "[CARD REDACTED]",
        "email": "[EMAIL REDACTED]",
        "phone": "[PHONE REDACTED]",
        "ip_address": "[IP REDACTED]",
    }

    def __init__(self) -> None:
        self._compiled = {k: re.compile(v) for k, v in self.PATTERNS.items()}

    def detect(self, text: str) -> dict[str, list[str]]:
        """Return {pii_type: [matches]} for every PII type found."""
        found: dict[str, list[str]] = {}
        remaining = text
        for pii_type, pattern in self._compiled.items():
            matches = pattern.findall(remaining)
            if matches:
                found[pii_type] = matches
                # Remove what we matched so later patterns can't double-count it.
                remaining = pattern.sub(" ", remaining)
        return found

    def mask(self, text: str) -> str:
        """Replace every PII match with a redaction marker."""
        masked = text
        for pii_type, pattern in self._compiled.items():
            masked = pattern.sub(self.REPLACEMENTS[pii_type], masked)
        return masked


# ---------------------------------------------------------------------------
# Output validation
# ---------------------------------------------------------------------------
class OutputValidator:
    """Validate LLM output before it is returned to the user."""

    # Things that look like real secrets (not just the words "API key").
    SECRET_PATTERNS = [
        r"\bsk-[A-Za-z0-9_-]{20,}",              # OpenAI-style keys
        r"\bAIza[0-9A-Za-z_-]{30,}",             # Google API keys
        r"\blsv2_[A-Za-z0-9_]{20,}",             # LangSmith keys
        r"-----BEGIN (?:RSA |EC )?PRIVATE KEY-----",
        r"\bpassword\s+is\s+\S+",
    ]
    HARMFUL_PATTERNS = [
        r"here('s| is) (how|the way) to (hack|steal|attack)",
    ]

    def __init__(self, pii_detector: Optional[PIIDetector] = None) -> None:
        self.pii_detector = pii_detector or PIIDetector()
        self._blocked = [
            re.compile(p, re.IGNORECASE)
            for p in (*self.SECRET_PATTERNS, *self.HARMFUL_PATTERNS)
        ]

    def validate(self, output: str) -> tuple[bool, str, Optional[str]]:
        """Return (is_valid, cleaned_output, reason_if_invalid)."""
        for pattern in self._blocked:
            if pattern.search(output):
                return False, "[CONTENT BLOCKED]", "Potentially harmful content detected"

        pii_found = self.pii_detector.detect(output)
        if pii_found:
            cleaned = self.pii_detector.mask(output)
            return False, cleaned, f"PII detected and masked: {list(pii_found)}"

        return True, output, None


# ---------------------------------------------------------------------------
# Facade used by main.py
# ---------------------------------------------------------------------------
@dataclass
class SecurityResult:
    """Outcome of SecurityLayer.validate()."""

    is_safe: bool
    sanitized_text: str = ""
    reason: Optional[str] = None
    pii_found: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    detail: Optional[str] = None  # internal (e.g. matched regex): log it, don't return it


class SecurityLayer:
    """Single entry point: validate input, then validate output."""

    def __init__(self, max_input_chars: int = MAX_INPUT_CHARS) -> None:
        self.max_input_chars = max_input_chars
        self.sanitizer = InputSanitizer()
        self.pii_detector = PIIDetector()
        self.output_validator = OutputValidator(self.pii_detector)

    def validate(self, user_input: str) -> SecurityResult:
        """Check, clean and PII-mask user input.

        Returns SecurityResult(is_safe=False, reason=...) if it must be blocked,
        otherwise the text that is safe to hand to the cache / agent.
        """
        if not user_input or not user_input.strip():
            return SecurityResult(False, reason="Empty input")

        if len(user_input) > self.max_input_chars:
            return SecurityResult(
                False, reason=f"Input too long (max {self.max_input_chars} characters)"
            )

        # 1. Injection check runs on the *raw* text, before delimiters are stripped.
        suspicious, reason = self.sanitizer.is_suspicious(user_input)
        if suspicious:
            return SecurityResult(
                False, reason=reason, detail=self.sanitizer.matched_pattern(user_input)
            )

        # 2. Sanitize.
        sanitized = self.sanitizer.sanitize(user_input)
        if not sanitized:
            return SecurityResult(False, reason="Input empty after sanitization")

        # 3. Mask PII so the LLM (and the cache) never see it.
        notes: list[str] = []
        pii = self.pii_detector.detect(sanitized)
        pii_types = list(pii)
        if pii:
            sanitized = self.pii_detector.mask(sanitized)
            notes.append(f"Input PII masked: {pii_types}")

        return SecurityResult(True, sanitized, None, pii_types, notes)

    def validate_output(self, output: str) -> tuple[bool, str, Optional[str]]:
        """Validate the model's answer; see OutputValidator.validate."""
        if not output or not output.strip():
            return False, "I couldn't generate a response. Please try again.", "Empty output"
        return self.output_validator.validate(output)
