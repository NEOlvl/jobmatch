"""Преобразование ответов hh в плоские словари для БД. Чистые функции."""
import html
import re
from datetime import datetime

_TAG = re.compile(r"<[^>]+>")
_BLOCK = re.compile(r"</?(?:p|li|ul|ol|br|div|h\d)[^>]*>", re.I)
_SPACES = re.compile(r"[ \t ]+")


def html_to_text(raw: str | None) -> str:
    if not raw:
        return ""
    text = _BLOCK.sub("\n", raw)
    text = html.unescape(_TAG.sub("", text))
    lines = (_SPACES.sub(" ", line).strip() for line in text.splitlines())
    return "\n".join(line for line in lines if line)


def _parse_dt(value: str | None) -> datetime | None:
    if not value:
        return None
    # hh отдаёт «2026-11-13T10:00:00+0300», fromisoformat в 3.12 это понимает
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def parse_vacancy(item: dict) -> dict:
    """item — ответ /vacancies/{id} (или элемент поиска: тогда описания и навыков нет)."""
    salary = item.get("salary") or item.get("salary_range") or {}
    employment = item.get("employment_form") or item.get("employment") or {}
    experience = item.get("experience") or {}
    snippet = item.get("snippet") or {}
    description = html_to_text(item.get("description")) or "\n".join(
        s for s in (snippet.get("requirement"), snippet.get("responsibility")) if s
    )
    return {
        "hh_id": str(item["id"]),
        "name": item.get("name", ""),
        "employer_name": (item.get("employer") or {}).get("name"),
        "area_name": (item.get("area") or {}).get("name"),
        "salary_from": salary.get("from"),
        "salary_to": salary.get("to"),
        "salary_currency": salary.get("currency"),
        "salary_gross": salary.get("gross"),
        "experience": experience.get("id"),
        "employment_form": employment.get("id"),
        "work_formats": [w.get("id") for w in item.get("work_format") or [] if w.get("id")],
        "key_skills": [k["name"] for k in item.get("key_skills") or [] if k.get("name")],
        "description": description,
        "url": item.get("alternate_url") or f"https://hh.ru/vacancy/{item['id']}",
        "published_at": _parse_dt(item.get("published_at")),
    }
