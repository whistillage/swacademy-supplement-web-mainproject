"""The request form's '기대 결과 예시' and the rules it lists, checked on the demo bundle.

The tests run without SPiKE (SPIKE_KEY is empty): lists with a basis come from the site's popularity + rules, the
fallback when SPiKE cannot be reached (source "fallback"). The SPiKE path is in test_spike.py."""

import pytest
from fastapi.testclient import TestClient

from app.engine import bundle, rec
from app.main import app
from app.schemas import Profile

client = TestClient(app)


def mains(recs):
    return [r.item.main.id if r.item.main else None for r in recs]


def test_d3_buyer_gets_k2_or_magnesium_not_vitamin_d():          # 기대 결과 1
    recs, source = rec.recommend(Profile(user_id="demo_d3"))
    assert source == "fallback"
    assert {"vitamin_k", "magnesium"} & set(mains(recs))
    assert "vitamin_d" not in mains(recs)                           # rule 4
    assert "D0002" not in [r.item.id for r in recs]                 # rule 3: the 240 softgel version


def test_multivitamin_buyer_gets_no_other_multivitamin():          # 기대 결과 2
    recs, _ = rec.recommend(Profile(user_id="demo_multi"))
    assert "multivitamin" not in mains(recs)


def test_no_blocked_or_drug_ingredients():                          # rules 1, 2
    for uid in ["demo_d3", "demo_multi", "demo_calcium", None]:
        recs, _ = rec.recommend(Profile(user_id=uid), limit=40)
        for r in recs:
            ings = bundle.contains_ing[r.item.id]
            assert not ings & {"melatonin", "yohimbe"}


def test_one_per_main_ingredient_and_three_per_brand():            # rules 8, 9
    recs, _ = rec.recommend(Profile(), limit=20)
    ms = [m for m in mains(recs) if m]
    assert len(ms) == len(set(ms))
    brands = [r.item.brand for r in recs]
    assert max(brands.count(b) for b in set(brands)) <= 3


def test_goal_keeps_only_goal_ingredients():                       # 기타 1-3
    recs, _ = rec.recommend(Profile(), goals=["eye"])
    assert recs and set(mains(recs)) <= rec.ref.goal_ingredients["eye"]


def test_new_member_taking_list_acts_as_bought():                  # 기타 1-2, 1-7
    recs, source = rec.recommend(Profile(taking=["D0008"]))        # Calcium Magnesium Zinc + D3
    assert source == "fallback"
    assert "calcium" not in mains(recs)
    assert any(n.text.startswith("칼슘과 함께") for r in recs for n in r.notes)


def test_detail_pairs_exclude_same_main_and_lift_complements():    # rules 10-12
    pairs, source = rec.pairs("D0001", Profile())
    assert source == "fallback"
    assert "vitamin_d" not in mains(pairs)
    assert pairs[0].notes and pairs[0].notes[0].text.startswith("비타민 D와 함께")


def test_allergy_flag_needs_consent():                              # 기타 1-6
    p = Profile(taking=["D0004"], allergens=["shellfish"], health_consent=True)
    notes = rec.item_notes("D0013", p)                              # krill oil
    assert any("갑각류" in n.text for n in notes)
    p.health_consent = False
    assert not any("갑각류" in n.text for n in rec.item_notes("D0013", p))


def test_children_products_hidden_unless_bought_for_children():    # 기타 1-1
    recs, _ = rec.recommend(Profile(), limit=40)
    assert "D0019" not in [r.item.id for r in recs]


@pytest.mark.parametrize("path", ["/health", "/meta", "/ranking", "/items?q=lutein", "/items/D0001"])
def test_get_endpoints(path):
    assert client.get(path).status_code == 200


def test_agent_eye_question():
    body = client.post("/agent/chat", json={"message": "요즘 눈이 건조해. 영양제 추천해줘"}).json()
    assert "eye" in body["goals"] and body["items"]
