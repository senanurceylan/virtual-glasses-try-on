"""Gözlük kataloğu ve öneri kurallarını veri tabanına aktarır.

Tekrar çalıştırılabilir (idempotent): kayıtlar slug / key üzerinden eklenir ya da güncellenir,
mükerrer kayıt oluşmaz. Yorumlara (reviews) dokunulmaz.

Kullanım (backend klasöründen):  .venv/bin/python -m app.seed
"""

import json
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import Glasses, RecommendationRule

DATA_DIR = Path(__file__).resolve().parent / "data"


def load_json(name: str) -> list[dict]:
    return json.loads((DATA_DIR / name).read_text(encoding="utf-8"))


def glasses_rows(items: list[dict]) -> list[dict]:
    """Frontend katalog nesnesini (glassesCatalog.js) tablo satırına çevirir."""
    rows = []
    for order, item in enumerate(items, start=1):
        style = item["style"]
        rows.append(
            {
                "slug": item["id"],
                "name": item["name"],
                "description": item["description"],
                "image_path": item["src"],
                "modes": item["modes"],
                "anchors": item["anchors"],
                "lens": style["lens"],
                "bridge": style["bridge"],
                "rim": style["rim"],
                "traits": style["traits"],
                "double_bridge": bool(style.get("doubleBridge", False)),
                "hand_drawn_svg": bool(style.get("handDrawnSvg", False)),
                "sort_order": order,
            }
        )
    return rows


def _upsert(session: Session, model, rows: list[dict], key: str) -> None:
    stmt = insert(model).values(rows)
    update_cols = {c: stmt.excluded[c] for c in rows[0] if c != key}
    update_cols["updated_at"] = func.now()
    session.execute(stmt.on_conflict_do_update(index_elements=[key], set_=update_cols))


def run_seed(session: Session) -> dict[str, int]:
    _upsert(session, Glasses, glasses_rows(load_json("glasses.json")), "slug")
    _upsert(session, RecommendationRule, load_json("recommendation_rules.json"), "key")
    session.commit()
    return {
        "glasses": session.scalar(select(func.count()).select_from(Glasses)),
        "recommendation_rules": session.scalar(select(func.count()).select_from(RecommendationRule)),
    }
