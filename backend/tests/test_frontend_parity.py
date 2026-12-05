"""Kayıpsız aktarım: veri tabanındaki veri, frontend kaynak kodundaki tanımla birebir aynı olmalı."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest
from sqlalchemy import select

from app.models import Glasses, RecommendationRule
from app.seed import load_json

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_DIR = BACKEND_DIR.parent


def _db_to_frontend(g: Glasses) -> dict:
    style = {"id": g.slug, "name": g.name, "description": g.description, "lens": g.lens, "bridge": g.bridge, "rim": g.rim, "traits": g.traits}
    if g.double_bridge:
        style["doubleBridge"] = True
    if g.hand_drawn_svg:
        style["handDrawnSvg"] = True
    return {
        "id": g.slug,
        "name": g.name,
        "description": g.description,
        "src": g.image_path,
        "anchors": g.anchors,
        "style": style,
        "modes": g.modes,
    }


@pytest.mark.skipif(shutil.which("node") is None, reason="node bulunamadı")
def test_glasses_match_live_frontend_catalog(db):
    out = subprocess.run(
        ["node", str(BACKEND_DIR / "scripts" / "export_frontend_data.mjs"), "--print"],
        check=True, capture_output=True, text=True, cwd=PROJECT_DIR,
    ).stdout
    frontend = json.loads(out)
    stored = [_db_to_frontend(g) for g in db.scalars(select(Glasses).order_by(Glasses.sort_order))]
    assert stored == frontend


def test_seed_file_matches_db(db):
    stored = [_db_to_frontend(g) for g in db.scalars(select(Glasses).order_by(Glasses.sort_order))]
    assert stored == load_json("glasses.json")


def test_rules_are_verbatim_from_recommendations_js(db):
    source = (PROJECT_DIR / "src" / "core" / "recommendations.js").read_text(encoding="utf-8")
    rules = db.scalars(select(RecommendationRule).order_by(RecommendationRule.sort_order)).all()
    assert [r.key for r in rules] == ["contrast", "length", "balance", "cheek"]
    for r in rules:
        assert f"key: '{r.key}'" in source or f'key: "{r.key}"' in source
        assert f"weight: {r.weight:g}" in source
        for text in (r.positive_face_reason, r.positive_face_caution, r.negative_face_reason, r.negative_face_caution):
            assert text in source, f"{r.key}: metin kaynakta yok → {text[:40]}"
