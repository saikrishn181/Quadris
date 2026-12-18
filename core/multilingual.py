"""Multilingual command normalization for Telugu, Hindi, English, and mixed speech."""

from __future__ import annotations

import re

_UNICODE_APP_MAP: tuple[tuple[str, str], ...] = (
    ("క్రోమ్", "chrome"),
    ("గూగుల్ క్రోమ్", "chrome"),
    ("యూట్యూబ్", "youtube"),
    ("స్పాటిఫై", "spotify"),
    ("జీమెయిల్", "gmail"),
    ("మెయిల్", "mail"),
    ("ఇమెయిల్", "email"),
    ("వాట్సాప్", "whatsapp"),
    ("నోట్‌ప్యాడ్", "notepad"),
    ("నోట్ ప్యాడ్", "notepad"),
    ("నోట్స్", "notes"),
    ("నోట్", "note"),
    ("కాలిక్యులేటర్", "calculator"),
    ("పాట", "song"),
    ("क्रोम", "chrome"),
    ("गूगल क्रोम", "chrome"),
    ("यूट्यूब", "youtube"),
    ("स्पॉटिफाई", "spotify"),
    ("स्पॉटीफाई", "spotify"),
    ("जीमेल", "gmail"),
    ("मेल", "mail"),
    ("ईमेल", "email"),
    ("व्हाट्सएप", "whatsapp"),
    ("नोटपैड", "notepad"),
    ("नोट्स", "notes"),
    ("नोट", "note"),
    ("कैलकुलेटर", "calculator"),
    ("गाना", "song"),
)

_UNICODE_ACTION_MAP: tuple[tuple[str, str], ...] = (
    ("ఓపెన్ చేసి", "open and"),
    ("తెరిచి", "open and"),
    ("ఓపెన్ చేయ్", "open"),
    ("ఓపెన్ చేయి", "open"),
    ("ఓపెన్ చెయ్యి", "open"),
    ("తెరువు", "open"),
    ("సెర్చ్ చేయి", "search"),
    ("సెర్చ్ చెయ్యి", "search"),
    ("వెతుకు", "search"),
    ("ప్లే చేయి", "play"),
    ("ప్లే చెయ్యి", "play"),
    ("రాయి", "write"),
    ("వెనక్కి వెళ్ళు", "go back"),
    ("खोलकर", "open and"),
    ("खोलो और", "open and"),
    ("खोलो", "open"),
    ("खोलिए", "open"),
    ("खोल दे", "open"),
    ("ओपन करो", "open"),
    ("सर्च करो", "search"),
    ("ढूंढो", "search"),
    ("चलाओ", "play"),
    ("बजाओ", "play"),
    ("प्ले करो", "play"),
    ("लिखो", "write"),
    ("बनाओ", "create"),
    ("वापस जाओ", "go back"),
    ("और", "and"),
)

_ROMAN_FILLER_RE = re.compile(
    r"^(?:hey\s+(?:qadris|quadris)|qadris|quadris|bro|anna|bhai|yaar|mama|dost|please|plz|zara|konchem|ek\s+bar)\b[\s,:-]*",
    re.IGNORECASE,
)

_TRAILING_VERB_OPEN_RE = re.compile(
    r"^(?P<target>.+?)\s+(?:open(?:\s+(?:cheyyi|cheyi|chey|chesi|karo|kardena|kar\s+do|kiyo|kijiye))?|kholo|kholiye|khol\s+do|teruvu|chalu\s+karo)[.!?]*$",
    re.IGNORECASE,
)

_LOCATIVE_SEARCH_RE = re.compile(
    r"^(?:open\s+|launch\s+)?(?P<site>youtube|spotify|google|chrome|github|wikipedia|amazon|reddit)\s+"
    r"(?:lo|lo\s+nundi|mein|me|par|pe|madhye|lo\s+poi|open\s+chesi|open\s+karke|khol\s+ke|kholo\s+aur)\s+"
    r"(?P<query>.+?)\s+(?:(?P<verb>search|play|find|listen|chalao|bajao|vetuku|pettu|chudu)(?:\s+(?:cheyyi|cheyi|chey|karo|kro))?)[.!?]*$",
    re.IGNORECASE,
)

_OPEN_AND_ACTION_TRAILING_RE = re.compile(
    r"^(?:open\s+)?(?P<site>[a-z0-9.\s]+?)\s+"
    r"(?:open\s+)?(?:chesi|karke|kholo|open\s+karo)\s+(?:aur|and|tarvata|inkaa)?\s*"
    r"(?P<query>.+?)\s+(?P<verb>search|find|play|chalao|bajao|listen|chudu|pettu)\s*(?:cheyyi|cheyi|chey|karo|kro)?[.!?]*$",
    re.IGNORECASE,
)

_DIRECT_SITE_VERB_FIRST_RE = re.compile(
    r"^(?:open\s+)?(?P<site>[a-z0-9.\s]+?)\s+(?:lo|mein|me|par|pe|and|aur|chesi|karke)\s+"
    r"(?P<verb>search|find|play|listen)\s+(?:for\s+)?(?P<query>.+?)(?:\s+(?:cheyyi|cheyi|chey|karo|kro|pettu|chudu))?[.!?]*$",
    re.IGNORECASE,
)

_SITE_QUERY_ACTION_RE = re.compile(
    r"^(?:(?:open|launch)\s+)?(?P<site>youtube|spotify|google|chrome|github|wikipedia|amazon|reddit)\s+"
    r"(?:(?:open|kholo)\s+)?(?:aur|and|then)?\s*(?P<verb>search|play|find|listen(?:\s+to)?)\s+(?:for\s+)?"
    r"(?P<query>.+?)(?:\s+(?:cheyyi|cheyi|chey|karo|kro|chalao|pettu))?[.!?]*$",
    re.IGNORECASE,
)

_GENERIC_SEARCH_TRAILING_RE = re.compile(
    r"^(?P<query>.+?)\s+(?:gurinchi|ke\s+baare\s+mein|ka\s+meaning)?\s*(?:google\s+(?:lo|pe|mein)\s+)?search\s+(?:cheyyi|cheyi|chey|karo|kro)[.!?]*$",
    re.IGNORECASE,
)

_MIXED_EMAIL_RE = re.compile(
    r"^(?:(?:open\s+)?(?:gmail|mail|email)\s+(?:lo|pe|mein|chesi|open\s+chesi|kholo|khol\s+ke|and|aur)?\s*)?"
    r"(?:(?P<recipient>.+?)\s+(?:ki|ko|ke\s+liye)\s+)?(?:e?mail|mail)\s+(?:rayi|likho|bhejo|draft\s+(?:cheyyi|karo)|pampu)"
    r"(?:\s+(?P<sep>about|regarding|saying|gurinchi|ke\s+baare\s+mein|:)\s*(?P<body>.+))?[.!?]*$",
    re.IGNORECASE,
)

_MIXED_NOTE_RE = re.compile(
    r"^(?:(?:open\s+)?(?:notepad|notes?(?:\s+app)?)\s+(?:lo|mein|pe|chesi|open\s+chesi|kholo|and|aur)?\s*)?"
    r"(?:oka\s+|ek\s+)?note\s+(?:rayi|likho|banao|create\s+(?:cheyyi|karo)|save\s+(?:cheyyi|karo))\s*[:,-]?\s*(?P<content>.+)$",
    re.IGNORECASE,
)

_BACK_HOME_MAP: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"^(?:venakki\s+vellu|back\s+vellu|wapas\s+jao|piche\s+jao)[.!?]*$", re.IGNORECASE), "back"),
    (re.compile(r"^(?:home\s+(?:screen\s+)?ki\s+vellu|home\s+jao|home\s+open\s+cheyyi)[.!?]*$", re.IGNORECASE), "home"),
    (re.compile(r"^(?:kinda(?:ki)?|neeche)\s+(?:scroll|swipe)\s*(?:cheyyi|chey|karo)?[.!?]*$", re.IGNORECASE), "scroll down"),
    (re.compile(r"^(?:pai(?:ki|na)|upar)\s+(?:scroll|swipe)\s*(?:cheyyi|chey|karo)?[.!?]*$", re.IGNORECASE), "scroll up"),
)


def _replace_unicode_tokens(text: str) -> str:
    out = text.replace("\u200c", "").replace("\u200d", "")
    for src, dst in _UNICODE_APP_MAP:
        out = out.replace(src, f" {dst} ")
    for src, dst in _UNICODE_ACTION_MAP:
        out = out.replace(src, f" {dst} ")
    out = re.sub(r"(?:లోన|లో|పై|में|पर)(?=\s|$)", " lo ", out)
    return re.sub(r"\s+", " ", out).strip()


def normalize_multilingual_command(raw_text: str) -> str:
    """Normalize English, Telugu, Hindi, and all mixed code-switched commands to canonical English."""
    if not isinstance(raw_text, str):
        return ""
    cleaned = raw_text.strip()
    if not cleaned:
        return ""

    cleaned = _replace_unicode_tokens(cleaned)
    while cleaned:
        updated = _ROMAN_FILLER_RE.sub("", cleaned, count=1).strip()
        if updated == cleaned:
            break
        cleaned = updated

    for pattern, canonical in _BACK_HOME_MAP:
        if pattern.fullmatch(cleaned):
            return canonical

    note_m = _MIXED_NOTE_RE.fullmatch(cleaned)
    if note_m and note_m.group("content").strip():
        return f"create a note: {note_m.group('content').strip()}"

    mail_m = _MIXED_EMAIL_RE.fullmatch(cleaned)
    if mail_m:
        recipient = (mail_m.group("recipient") or "").strip()
        body = (mail_m.group("body") or "").strip()
        if body:
            to_part = f" to {recipient}" if recipient else ""
            return f"open gmail and draft a mail{to_part} about {body}"

    for pattern in (_LOCATIVE_SEARCH_RE, _OPEN_AND_ACTION_TRAILING_RE, _DIRECT_SITE_VERB_FIRST_RE, _SITE_QUERY_ACTION_RE):
        m = pattern.fullmatch(cleaned)
        if not m:
            continue
        site = m.group("site").strip()
        verb_raw = (m.groupdict().get("verb") or m.group(2) or "search").strip().lower()
        verb = "play" if verb_raw in {"play", "chalao", "bajao", "listen", "listen to"} else "search"
        query = m.group("query").strip()
        if site and query:
            return f"open {site} and {verb} {query}"

    gen_m = _GENERIC_SEARCH_TRAILING_RE.fullmatch(cleaned)
    if gen_m and gen_m.group("query").strip():
        return f"google {gen_m.group('query').strip()}"

    open_m = _TRAILING_VERB_OPEN_RE.fullmatch(cleaned)
    if open_m and open_m.group("target").strip():
        target = re.sub(r"\s+(?:ni|nu|ko|app)$", "", open_m.group("target").strip(), flags=re.IGNORECASE).strip()
        if target:
            return f"open {target}"

    stripped_suffix = re.sub(r"\s+(?:cheyyi|cheyi|chey|karo|kro|please)$", "", cleaned, flags=re.IGNORECASE).strip()
    return stripped_suffix or cleaned
