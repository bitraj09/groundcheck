"""Deterministic, deliberately conservative claim verification."""

import re
from decimal import Decimal
from dataclasses import dataclass


VERDICTS = ("SUPPORTED", "UNSUPPORTED", "CONTRADICTED", "OFF_TOPIC")

ALIASES = {
    "customers": "customer", "clients": "customer", "client": "customer",
    "purchases": "purchase", "products": "product", "items": "product",
    "item": "product", "returns": "return", "returning": "return",
    "refunds": "refund", "processed": "process", "processing": "process",
    "allowed": "permit", "permitted": "permit", "allow": "permit",
    "allows": "permit", "requires": "require", "required": "require",
    "free": "gratis", "complimentary": "gratis", "shipping": "shipping",
    "received": "receive", "receives": "receive", "delivered": "deliver",
    "delivers": "deliver", "cancelled": "cancel", "canceled": "cancel",
    "cancellation": "cancel", "members": "member", "days": "day",
    "hours": "hour", "weeks": "week", "minutes": "minute",
}
STOP = set("a an the is are was were be been being can may must to of for in on at by with and it its their they them within than will should do does did has have had not no".split())
CONDITION = re.compile(r"\b(if|unless|except|only|provided|when|where|subject to|excluding|without|for members|for premium)\b", re.I)
NEGATION = re.compile(r"\b(?:not|never|no|cannot|can't|isn't|aren't|doesn't|don't|won't)\b", re.I)
TOKEN = re.compile(r"\d+(?:\.\d+)?|[^\W\d_]+(?:'[^\W\d_]+)?|[^\w\s.,;!?]", re.I)
UNITS = {"minute": ("time", 1), "hour": ("time", 60), "day": ("time", 1440),
         "week": ("time", 10080), "business day": ("business_day", 1), "dollar": ("dollar", 1)}


@dataclass(frozen=True)
class Passage:
    text: str


def sentences(text: str) -> list[str]:
    """Split on sentence boundaries and newlines while retaining original wording."""
    return [part.strip() for part in re.split(r"(?<=[.!?])\s+|\n+", text) if part.strip()]


def reference_passages(text: str) -> list[Passage]:
    passages: list[Passage] = []
    starts: list[int] = []
    cursor = 0
    for sentence in sentences(text):
        if sentence.endswith("?"):
            continue
        start = text.find(sentence, cursor)
        cursor = start + len(sentence)
        if passages and re.match(r"(?:this|these|that|however|except|unless|only)\b", sentence, re.I):
            passages[-1] = Passage(text[starts[-1]:cursor])
        else:
            passages.append(Passage(sentence))
            starts.append(start)
    return passages


def extract_claims(text: str) -> list[str]:
    claims = []
    for sentence in sentences(text):
        if sentence.endswith("?") or not any(c.isalnum() for c in sentence):
            continue
        # Split only clauses with an explicit subject and finite verb.
        parts = re.split(r"\s+(?:and|but)\s+(?=(?:the |a |an )?[\w-]+(?:\s+[\w-]+)?\s+(?:is|are|can|may|must|will|does|do|has|have)\b)", sentence, flags=re.I)
        if len(parts) > 1 and CONDITION.search(sentence):
            parts = [sentence]
        claims.extend(part.strip().rstrip(".,;!? ") + "." if len(parts) > 1 else part.strip() for part in parts)
    return claims


def tokens(text: str) -> list[str]:
    return [ALIASES.get(word, word) for word in TOKEN.findall(text.lower())]


def content(text: str) -> set[str]:
    return {word for word in tokens(text) if word not in STOP and not word.isdigit()}


def signature(text: str) -> tuple[str, bool, tuple | None]:
    """Normalize a narrow set of equivalent forms; retain grammatical markers."""
    normalized = text.lower().replace("cannot", "can not").replace("can't", "can not")
    normalized = normalized.replace("isn't", "is not").replace("aren't", "are not")
    normalized = normalized.replace("doesn't", "does not").replace("don't", "do not").replace("won't", "will not")
    negations = list(NEGATION.finditer(normalized))
    condition = CONDITION.search(normalized)
    simple_negation = len(negations) == 1 and (not condition or negations[0].start() < condition.start())
    negative = bool(simple_negation and re.search(r"\b(?:can|may|must|will|is|are|was|were|do|does|did)\s+not\b", normalized))
    if negative:
        normalized = re.sub(r"\b(can|may|must|will|is|are|was|were|do|does|did)\s+not\b", r"\1", normalized)
    normalized = re.sub(r"\b(?:a|an|the)\s+", "", normalized)
    normalized = re.sub(r"\b(?:is|are|was|were)\s+(not\s+)?(processed|delivered|received)\b", lambda match: (match.group(1) or "") + match.group(2), normalized)
    normalized = re.sub(r"\b(?:can|may)\s+(?:be\s+)?(?:allowed|permitted)\b", "can", normalized)
    normalized = re.sub(r"\bmay\s+(?=return\b|cancel\b|receive\b)", "can ", normalized)
    normalized = re.sub(r"\b\d{1,3}(?:,\d{3})+\b", lambda m: m.group().replace(",", ""), normalized)
    normalized = re.sub(r"\$(\d+(?:\.\d+)?)\b", r"\1 dollars", normalized)
    quantity = None
    match = re.search(r"\b(\d+(?:\.\d+)?)\s+(business\s+days?|days?|hours?|weeks?|minutes?|dollars?)\b", normalized)
    if match:
        unit = "business day" if match.group(2).startswith("business") else match.group(2).rstrip("s")
        kind, multiplier = UNITS[unit]
        quantity = (kind, Decimal(match.group(1)) * multiplier)
        normalized = normalized[:match.start()] + " quantity " + normalized[match.end():]
    words = tokens(normalized)
    words = [word for word in words if word not in {"do", "does", "did"}]
    return " ".join(words), negative, quantity


def retrieve(claim: str, passages: list[Passage]) -> Passage | None:
    target = content(claim)
    ranked = sorted(passages, key=lambda passage: len(target & content(passage.text)), reverse=True)
    return ranked[0] if ranked and target & content(ranked[0].text) else None


def reference_signatures(passages):
    """Keep the original quote even when matching one independent clause."""
    for passage in passages:
        yield passage, signature(passage.text)
        if len(sentences(passage.text)) == 1:
            clauses = extract_claims(passage.text)
            if len(clauses) > 1:
                for clause in clauses:
                    yield passage, signature(clause)


def verify(claim: str, passages: list[Passage], aligned) -> tuple[str, str | None, str]:
    claim_shape, claim_negative, claim_quantity = signature(claim)
    matches = [(p, neg, qty) for p, (shape, neg, qty) in aligned if shape == claim_shape]
    exact_value = claim_shape.endswith((" is quantity", " takes quantity", " costs quantity"))
    same = [(p, neg) for p, neg, qty in matches if qty == claim_quantity]
    values = {qty for _, neg, qty in matches if not neg and qty and claim_quantity
              and qty[0] == claim_quantity[0]}
    if len({neg for _, neg in same}) > 1 or (exact_value and len(values) > 1):
        return "UNSUPPORTED", None, "The reference contains conflicting statements about this claim."
    shape = claim_shape
    for passage, negative, quantity in sorted(matches, key=lambda m: m[2] != claim_quantity):
        if quantity == claim_quantity:
            if negative != claim_negative:
                return "CONTRADICTED", passage.text, "The aligned statement has opposite polarity."
            return "SUPPORTED", passage.text, "The reference matches the claim and its qualifiers."
        if quantity and claim_quantity and quantity[0] == claim_quantity[0] and negative == claim_negative:
            if "within quantity" in shape:
                if CONDITION.search(claim) or not shape.endswith("within quantity"):
                    return "UNSUPPORTED", passage.text, "The time limit may affect eligibility."
                if "can return" in shape and claim_quantity[1] <= quantity[1] and not negative:
                    return "SUPPORTED", passage.text, "The claimed window falls within the permitted period."
                if re.search(r"\b(?:arrives|process|deliver|receive|ships) within quantity$", shape) and "can" not in shape.split() and claim_quantity[1] >= quantity[1] and not negative:
                    return "SUPPORTED", passage.text, "The reference deadline is at least as strict as the claim."
                return "UNSUPPORTED", passage.text, "The reference deadline does not establish the claimed deadline."
            if exact_value and not negative:
                return "CONTRADICTED", passage.text, "The aligned statements specify different quantities."
    evidence = retrieve(claim, passages)
    if evidence:
        return "UNSUPPORTED", evidence.text, "Related evidence does not establish the full claim."
    # Missing overlap alone is weak evidence of a topic change in support answers.
    policy_terms = set("refund return shipping delivery order fee warranty payment exchange discount support tracking cancel customer product".split())
    if not passages or content(claim) & policy_terms or len(content(claim)) < 2:
        return "UNSUPPORTED", None, "No passage establishes this claim."
    return "OFF_TOPIC", None, "No shared subject terms were found in the reference."


def evaluate(reference_text: str, answer_text: str) -> dict:
    if not isinstance(reference_text, str) or not reference_text.strip():
        raise ValueError("Reference must be a non-empty string.")
    if not any(c.isalnum() for c in reference_text):
        raise ValueError("Reference must contain text.")
    if not isinstance(answer_text, str) or not answer_text.strip():
        raise ValueError("Answer must be a non-empty string.")
    passages = reference_passages(reference_text)
    aligned = list(reference_signatures(passages))
    claims = []
    counts = {verdict.lower(): 0 for verdict in VERDICTS}
    for claim_id, claim in enumerate(extract_claims(answer_text), 1):
        verdict, evidence, reason = verify(claim, passages, aligned)
        counts[verdict.lower()] += 1
        claims.append(dict(claim_id=claim_id, claim=claim, verdict=verdict, evidence=evidence, reason=reason))
    total = len(claims)
    overall = "NO_CLAIMS" if not total else "SUPPORTED" if counts["supported"] == total else "PARTIALLY_SUPPORTED" if counts["supported"] else "NOT_SUPPORTED"
    return dict(overall_verdict=overall, total_claims=total, summary=counts,
                groundedness_score=round(counts["supported"] / total, 4) if total else None, claims=claims)
