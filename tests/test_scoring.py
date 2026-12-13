from app.matching.scoring import score_vacancy

SKILLS = {"python": 10, "fastapi": 8, "sqlalchemy": 6, "postgresql": 6, "docker": 4, "redis": 3, "celery": 3, "git": 2}
STOPS = ["1c", "php", "java"]


def score(**kw):
    kw.setdefault("name", "")
    kw.setdefault("key_skills", [])
    kw.setdefault("description", "")
    kw.setdefault("salary_from", None)
    kw.setdefault("salary_to", None)
    kw.setdefault("profile_skills", SKILLS)
    kw.setdefault("stop_words", STOPS)
    kw.setdefault("min_salary", 90_000)
    return score_vacancy(**kw)


def test_full_match_in_key_skills():
    r = score(name="Backend Python", key_skills=["Python", "FastAPI", "SQLAlchemy", "PostgreSQL", "Docker", "Redis", "Celery", "Git"])
    assert r.score == 100
    assert len(r.matched_key_skills) == 8


def test_text_mention_half_weight():
    # весь профиль только в тексте → половинные веса → ~50
    r = score(name="Python backend", description="fastapi sqlalchemy postgresql docker redis celery git")
    assert 45 <= r.score <= 55
    assert not r.matched_key_skills
    assert "fastapi" in r.matched_in_text


def test_stop_word_penalty():
    base = score(key_skills=["Python", "FastAPI"])
    hit = score(key_skills=["Python", "FastAPI"], description="интеграция с 1С предприятие")
    assert hit.score < base.score
    assert hit.stop_hits == ["1c"]


def test_low_salary_penalty():
    base = score(key_skills=["Python"], salary_from=150_000)
    low = score(key_skills=["Python"], salary_from=60_000, salary_to=70_000)
    assert low.score < base.score
    assert low.salary_ok is False


def test_no_salary_is_neutral():
    a = score(key_skills=["Python"])
    b = score(key_skills=["Python"], salary_from=200_000)
    assert a.score == b.score
    assert a.salary_ok is None


def test_salary_to_counts_when_from_missing():
    r = score(key_skills=["Python"], salary_to=95_000)
    assert r.salary_ok is True
    assert "вилка ниже" not in " ".join(r.reasons)


def test_zero_when_nothing_matches():
    r = score(name="Сантехник", description="ремонт труб")
    assert r.score == 0
    assert r.matched_key_skills == []


def test_reasons_explain_score():
    r = score(key_skills=["Python", "FastAPI"], description="php legacy")
    txt = " ".join(r.reasons)
    assert "python" in txt and "стоп-слово" in txt
