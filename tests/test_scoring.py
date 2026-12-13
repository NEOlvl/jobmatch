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


def test_senior_title_penalized():
    base = score(name="Python-разработчик", key_skills=["Python", "FastAPI"])
    senior = score(name="Senior Python-разработчик", key_skills=["Python", "FastAPI"])
    lead = score(name="Руководитель команды Python", key_skills=["Python", "FastAPI"])
    assert senior.score == base.score - 25
    assert lead.score < base.score


def test_middle_plus_is_senior_plain_middle_mild():
    mid = score(name="Middle Python Developer", key_skills=["Python"])
    midplus = score(name="Middle+ Python Developer", key_skills=["Python"])
    assert midplus.score < mid.score  # middle+ попадает в senior-штраф (25), middle — 10


def test_junior_title_boosted():
    base = score(name="Python-разработчик", key_skills=["Python"])
    jun = score(name="Junior Python-разработчик", key_skills=["Python"])
    assert jun.score > base.score


def test_experience_requirement_penalty():
    keys = ["Python", "FastAPI", "SQLAlchemy", "PostgreSQL", "Docker"]
    base = score(key_skills=keys, experience="between1And3")
    hard = score(key_skills=keys, experience="between3And6")
    very = score(key_skills=keys, experience="moreThan6")
    assert hard.score == base.score - 30
    assert very.score < hard.score


def test_essay_mill_stopword_kills_score():
    r = score(name="Автор студенческих работ (программирование)", key_skills=["Python", "FastAPI"],
              stop_words=["студенческ"])
    assert r.score == 0 or "стоп-слово" in " ".join(r.reasons)
