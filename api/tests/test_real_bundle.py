"""실제 번들(SPiKE export, supplement_v2)과 텍스트 벡터, 데이터셋 리뷰로 확인한다. 폴더가 없으면 건너뛴다.

    cd api && pytest tests/test_real_bundle.py -v

찾는 곳 (환경변수가 먼저):
  REAL_BUNDLE_DIR     ~/Downloads/export_supplement_v2
  REAL_TEXT_ITEM_DIR  ~/Downloads/export_supplement_v2_text
  REAL_TEXT_USER_DIR  ~/Downloads/export_supplement_v2_text_user
  REAL_AMAZON_DIR     api/data/amazon (tools/build_amazon_data.py 결과)
  REAL_REFERENCE_DIR  ~/Downloads/submission_supplement_v2/reference, 없으면 api/data/reference

다른 테스트는 데모 번들로 서버(app.engine)를 띄우므로, 여기서는 번들을 따로 읽고, API 는 실제 번들을 가리키는
환경변수로 서버를 새 프로세스에서 띄워 확인한다.
"""

import csv
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

API = Path(__file__).resolve().parents[1]
DOWNLOADS = API.parents[1]


def _dir(env: str, *fallbacks: Path) -> Path | None:
    if os.getenv(env):
        p = Path(os.environ[env]).expanduser()
        return p if p.exists() else None
    return next((p for p in fallbacks if p.exists()), None)


BUNDLE = _dir("REAL_BUNDLE_DIR", API / "data" / "bundle", DOWNLOADS / "export_supplement_v2")
TEXT_ITEM = _dir("REAL_TEXT_ITEM_DIR", API / "data" / "text_item", DOWNLOADS / "export_supplement_v2_text")
TEXT_USER = _dir("REAL_TEXT_USER_DIR", API / "data" / "text_user", DOWNLOADS / "export_supplement_v2_text_user")
AMAZON = _dir("REAL_AMAZON_DIR", API / "data" / "amazon")
REFERENCE = _dir("REAL_REFERENCE_DIR", DOWNLOADS / "submission_supplement_v2" / "reference", API / "data" / "reference")

pytestmark = pytest.mark.skipif(BUNDLE is None, reason="실제 번들 폴더가 없음 (REAL_BUNDLE_DIR)")


@pytest.fixture(scope="module")
def real():
    from app import config
    from app.bundle import check_bundle_files, load_bundle, load_text_items
    from app.reference import load_reference
    from app.reviews import load_reviews
    from app.service import Recommender

    ref = load_reference(REFERENCE)
    b = load_bundle(BUNDLE, ref)
    check_bundle_files(b)
    if TEXT_ITEM:
        b.item_text = load_text_items(TEXT_ITEM, b)
    revs = load_reviews(AMAZON, b)
    return b, ref, Recommender(b, ref, revs), revs, config


def mains(recs):
    return [r.item.main.id if r.item.main else None for r in recs]


# ---------- 번들 ----------
def test_scores_match_the_exports_sample(real):
    b = real[0]
    with open(BUNDLE / "sample_scores.csv", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert rows
    for r in rows:
        u, i = b.user_row[r["user_id"]], b.by_id[r["item_id"]].row
        assert abs(float(b.item_emb[i].astype(np.float64) @ b.user_emb[u].astype(np.float64)) - float(r["score"])) < 1e-4


def test_kg_ingredients_resolve_to_the_reference(real):
    b, ref = real[0], real[1]
    names = [n for it in b.items for n in [*it.many("has_main_ingredient"), *it.many("contains_ingredient")]]
    assert names and all(ref.ingredient_of(n) for n in names)


def test_model_users_get_model_scores_and_rules_hold(real):
    b, _, rec, _, config = real
    for uid in list(b.user_row)[::3000]:                               # SPiKE 없이: 사이트의 인기 순 + 규칙
        recs, source = rec.recommend(rec_profile(uid), limit=10)
        assert source == "fallback" and len(recs) == 10
        owned = {b.main_ing[b.items[r].id] for r in b.purchases[b.user_row[uid]]} - {None}
        ms = [m for m in mains(recs) if m]
        assert not set(ms) & owned                                       # rule 4
        assert len(ms) == len(set(ms))                                   # rule 8
        brands = [r.item.brand for r in recs if r.item.brand]
        assert not brands or max(brands.count(x) for x in set(brands)) <= config.CAP_SAME_BRAND   # rule 9
        for r in recs:
            assert not b.contains_ing[r.item.id] & (rec.rules.blocked | rec.rules.drugs)        # rules 1, 2


def test_infant_and_pregnancy_products_hidden_from_general_lists(real):   # 기타 1-1, 실제 KG 값
    b, _, rec, _, config = real
    assert {"infants", "pregnant and nursing women"} <= {x for it in b.items for x in it.many("intended_for")}
    recs, _ = rec.recommend(rec_profile(None), limit=40)
    for r in recs:
        assert not set(r.item.intended_for) & config.RESTRICTED_TARGETS


def rec_profile(uid):
    from app.schemas import Profile
    return Profile(user_id=uid)


# ---------- 텍스트 벡터 ----------
@pytest.mark.skipif(TEXT_ITEM is None, reason="텍스트 벡터 폴더가 없음")
def test_text_vectors_line_up_with_the_bundle(real):
    b = real[0]
    assert b.item_text.shape == (len(b.items), 64)
    assert np.allclose(np.linalg.norm(b.item_text, axis=1), 1, atol=1e-4)
    ids = (TEXT_ITEM / "item_ids.txt").read_text(encoding="utf-8").split()
    assert ids == [it.id for it in b.items]


@pytest.mark.skipif(TEXT_ITEM is None, reason="텍스트 벡터 폴더가 없음")
def test_other_training_runs_text_vectors_are_refused(real, tmp_path):
    from app.bundle import BundleMismatch, load_text_items
    other = tmp_path / "text"
    other.mkdir()
    for f in ("item_ids.txt", "item_text_emb.f32"):
        (other / f).symlink_to(TEXT_ITEM / f)
    m = json.loads((TEXT_ITEM / "manifest.json").read_text(encoding="utf-8"))
    m["modelVersion"] = "another-run"
    (other / "manifest.json").write_text(json.dumps(m), encoding="utf-8")
    with pytest.raises(BundleMismatch, match="modelVersion"):
        load_text_items(other, real[0])


@pytest.mark.skipif(TEXT_USER is None, reason="사용자 텍스트 벡터 폴더가 없음")
def test_user_text_vectors_are_from_the_same_run(real):
    from app.bundle import check_text_user
    assert check_text_user(TEXT_USER, real[0])["modelVersion"] == real[0].manifest["modelVersion"]


def test_similar_items_leave_out_the_wishlist(real):
    b, _, rec, _, _ = real
    seed = next(it for it in b.items if b.main_ing[it.id] == "vitamin_d")
    out, source = rec.similar_items([seed.id], rec_profile(None), limit=5)
    assert source == "fallback" and len(out) == 5 and seed.id not in [r.item.id for r in out]


# ---------- 데이터셋 리뷰 ----------
needs_amazon = pytest.mark.skipif(AMAZON is None or not (AMAZON / "reviews.sqlite").exists(),
                                  reason="tools/build_amazon_data.py 결과가 없음")


@needs_amazon
def test_review_counts_cover_the_bundle(real):
    b, _, rec, revs, _ = real
    assert revs.available and len(revs.demo_users) == 3
    with_reviews = sum(1 for it in b.items if revs.of(it.id).count)
    assert with_reviews / len(b.items) > 0.95
    top = max(b.items, key=lambda it: revs.of(it.id).count)
    st = revs.of(top.id)
    assert sum(st.dist) == st.count and 1 <= st.avg <= 5
    assert rec.item_out(top).review_count == st.count
    page = revs.page(top.id, 20, 0)
    assert len(page) == 20 and page[0].ts >= page[-1].ts


@needs_amazon
def test_demo_users_are_model_users_with_bundle_purchases(real):
    b, _, _, revs, _ = real
    for u in revs.demo_users:
        assert u["model_user_id"] in b.user_row
        bought = {b.items[r].id for r in b.purchases[b.user_row[u["model_user_id"]]]}
        reviewed = {r.item_id for r in revs.by_user(u["model_user_id"])}
        assert reviewed and reviewed <= set(b.by_id) and bought <= reviewed | bought
        assert reviewed & bought


# ---------- API (실제 번들로 새 프로세스) ----------
API_CHECK = r'''
import json, sys
from fastapi.testclient import TestClient
from app.main import app
from app.engine import bundle, reviews
out = {}
with TestClient(app) as c:
    h = c.get("/health").json()
    out["health"] = h
    out["recommend_guest"] = len(c.post("/recommend", json={}).json()["items"])
    accounts = c.get("/meta").json()["demo_accounts"]
    out["accounts"] = len(accounts)
    for a in accounts:
        tok = c.post("/auth/email/login", json={"email": a["email"], "password": a["password"]}).json()["token"]
        hd = {"Authorization": f"Bearer {tok}"}
        me = c.get("/me", headers=hd).json()
        orders = c.get("/me/orders", headers=hd).json()
        myrev = c.get("/me/reviews", headers=hd).json()
        rec = c.post("/recommend", json={}, headers=hd).json()
        cab = c.get("/me/cabinet", headers=hd).json()
        wish = c.get("/me/wishlist", headers=hd).json()
        item = myrev[0]["item_id"]
        listed = c.get(f"/items/{item}/reviews?limit=100", headers=hd).json()
        summ = c.get(f"/items/{item}/reviews/summary").json()
        out[a["email"]] = dict(model=me["model_user_id"] == a["model_user_id"], source=rec["source"],
                               orders=len(orders), delivered=all(o["status"] == "delivered" for o in orders),
                               lines=sum(len(o["lines"]) for o in orders), reviews=len(myrev), dataset=a["reviews"],
                               cabinet=len(cab), wishlist=len(wish),
                               mine_once=sum(1 for r in listed if r["mine"]) == 1,
                               no_dup=not any(r["source"] == "amazon" and r["author"].endswith(a["model_user_id"][-4:].upper()) for r in listed),
                               summary_ok=summ["count"] == summ["amazon"] + summ["members"])
    d = c.post("/auth/demo/2").json()
    out["demo_login"] = bool(d["token"])
print(json.dumps(out))
'''


@needs_amazon
def test_api_with_real_bundle_and_demo_users(tmp_path):
    env = dict(os.environ, BUNDLE_DIR=str(BUNDLE), TEXT_ITEM_DIR=str(TEXT_ITEM or ""),
               TEXT_USER_DIR=str(TEXT_USER or ""), AMAZON_DIR=str(AMAZON), AMAZON_RAW="", AMAZON_META="", REFERENCE_DIR=str(REFERENCE),
               DATABASE_URL=f"sqlite:///{tmp_path / 'real.db'}", DEV_LOGIN="1")
    p = subprocess.run([sys.executable, "-c", API_CHECK], cwd=API, env=env, capture_output=True, text=True,
                       timeout=600)
    assert p.returncode == 0, p.stderr[-3000:]
    out = json.loads(p.stdout.strip().splitlines()[-1])
    assert out["health"]["items"] == 18129 and out["health"]["text_vectors"].get("item")
    assert out["recommend_guest"] == 10 and out["accounts"] == 3 and out["demo_login"]
    for email, u in ((k, v) for k, v in out.items() if "@" in k):
        assert u["model"] and u["source"] in ("model", "fallback"), email      # fallback: SPiKE 없이
        assert u["orders"] >= 1 and u["delivered"] and u["reviews"] == u["dataset"] >= 1, (email, u)
        assert u["cabinet"] >= 1 and u["mine_once"] and u["no_dup"] and u["summary_ok"], (email, u)


def test_hub_ingredients_removed_from_the_kg_are_restored_for_the_rules(real):
    """supplement_v2 KG 에서 빠진 Vitamin C·D, Magnesium, Zinc 를 라벨·분류·상품명으로 되살린다 (규칙 전용)."""
    b, _, rec, _, _ = real
    assert {"vitamin_d", "magnesium"} <= set(b.restored["ingredients"])
    d3 = [it for it in b.items if b.main_ing[it.id] == "vitamin_d"]
    assert len(d3) > 200
    from app.schemas import Profile
    recs, _ = rec.recommend(Profile(taking=[d3[0].id]), limit=10)          # 기대 결과 1: D3 산 사람
    assert "vitamin_d" not in mains(recs)
    assert {"vitamin_k", "magnesium"} & set(mains(recs))


def test_dose_check_adds_label_amounts_against_mfds_limits(real):
    from app.agent_tools import Doses, dose_check
    b, _, rec, _, _ = real
    doses = Doses(REFERENCE)
    assert len(doses.items) > 3000 and abs(doses.limits["vitamin_d"] - 0.01) < 1e-9     # 비타민 D 10 µg
    d3 = [i for i in doses.items if i in b.by_id and "vitamin_d" in doses.items[i]][:3]
    out = dose_check(rec, doses, d3)
    row = next(r for r in out["table"]["rows"] if r[0] == "비타민 D")
    assert row[2] == "10 µg" and row[3].endswith("%")


@needs_amazon
def test_review_summary_on_real_reviews(real):
    from app.agent_tools import review_summary
    b, _, rec, revs, _ = real
    if not revs.texts_ok:
        pytest.skip("리뷰 본문 원본(interactions.jsonl)이 없음: README '리뷰 본문 받기'")
    top = max(b.items, key=lambda it: revs.of(it.id).count)
    s = review_summary(rec, top.id, 200)
    assert "리뷰" in s["text"] and s["table"] and s["table"]["rows"]
