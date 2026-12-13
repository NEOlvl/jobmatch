"""Скоринг вакансии под профиль резюме. Чистые функции, без IO.

Логика: навыки профиля с весами ищутся в key_skills (полный вес) и в тексте
(половина веса); сумма нормализуется к 0–100. Стоп-слова дают штраф.
Зарплатная вилка ниже min_salary — штраф, отсутствие зарплаты — нейтрально.
"""
from dataclasses import dataclass, field

STOP_WORD_PENALTY = 25
LOW_SALARY_PENALTY = 30

# Кириллические буквы-двойники латиницы: «1С» пишут то так, то эдак,
# «python» в тексте может оказаться с кириллической «а» и т.п.
_HOMOGLYPHS = str.maketrans("aceopxy", "асеорху")  # латиница -> кириллица


def _variants(token: str) -> set[str]:
    """Исходный токен + вариант с заменой латиницы на кириллические двойники."""
    out = {token}
    swapped = token.translate(_HOMOGLYPHS)
    if swapped != token:
        out.add(swapped)
    return out


def _contains(text: str, token: str) -> bool:
    return any(v in text for v in _variants(token))


@dataclass
class ScoreResult:
    score: int
    matched_key_skills: list[str] = field(default_factory=list)
    matched_in_text: list[str] = field(default_factory=list)
    stop_hits: list[str] = field(default_factory=list)
    salary_ok: bool | None = None  # None — зарплата не указана
    reasons: list[str] = field(default_factory=list)


def score_vacancy(
    *,
    name: str,
    key_skills: list[str],
    description: str,
    salary_from: int | None,
    salary_to: int | None,
    profile_skills: dict[str, float],
    stop_words: list[str],
    min_salary: int = 0,
) -> ScoreResult:
    text = f"{name}\n{description}".lower()
    skills_lower = {s.lower() for s in key_skills}

    max_weight = sum(profile_skills.values()) or 1.0
    raw = 0.0
    matched_keys: list[str] = []
    matched_text: list[str] = []
    for skill, weight in profile_skills.items():
        if skill in skills_lower:
            raw += weight
            matched_keys.append(skill)
        elif _contains(text, skill):
            raw += weight / 2
            matched_text.append(skill)

    stop_hits = [w for w in stop_words if _contains(text, w.lower())]
    penalty = STOP_WORD_PENALTY * len(stop_hits)

    best_salary = max((v for v in (salary_from, salary_to) if v), default=None)
    salary_ok: bool | None = None
    if best_salary is not None and min_salary:
        salary_ok = best_salary >= min_salary
        if not salary_ok:
            penalty += LOW_SALARY_PENALTY

    score = round(max(0.0, min(100.0, raw / max_weight * 100 - penalty)))

    reasons = []
    if matched_keys:
        reasons.append("навыки: " + ", ".join(sorted(matched_keys)))
    if matched_text:
        reasons.append("упомянуты в тексте: " + ", ".join(sorted(matched_text)))
    for w in stop_hits:
        reasons.append(f"стоп-слово «{w}» (−{STOP_WORD_PENALTY})")
    if salary_ok is False:
        reasons.append(f"вилка ниже минимума (−{LOW_SALARY_PENALTY})")

    return ScoreResult(
        score=score,
        matched_key_skills=sorted(matched_keys),
        matched_in_text=sorted(matched_text),
        stop_hits=stop_hits,
        salary_ok=salary_ok,
        reasons=reasons,
    )
