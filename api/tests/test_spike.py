"""SPiKE 연결: 추천 목록은 MCP recommend, AI 영양 도우미의 추천은 추천 에이전트(A2A).

진짜 서버 대신 가짜(FakeMcp, FakeAgent, FakeClaude)로 사이트 쪽을 확인한다: 보내는 것 (기준, 동의한 건강 정보만,
보고 있는 상품, purpose), 카드 문구 (SPiKE 가 적용한 규칙 → 사이트의 말, 주의는 사이트가 직접), 성분만 입력한 것 빼기,
닿지 않을 때의 대체 목록, 도우미의 도구와 되묻기 답.
"""
import json
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app import engine
from app.chat_claude import Helper
from app.main import app
from app.schemas import ChatTurn, Profile
from app.spike import AgentReply, SpikeDown, SpikeToolError

client = TestClient(app)
rec = engine.rec


class FakeMcp:
    """recommend 를 받으면 정해 둔 상품을 돌려준다 (부른 인자는 calls 에)."""

    def __init__(self, items=(), error=None):
        self.items, self.error, self.calls = list(items), error, []

    def recommend(self, **arguments):
        self.calls.append(arguments)
        if self.error:
            raise self.error
        return {"items": [{"item_id": i, "name": i, "score": 1.0 - n / 10, "model_score": 0.5, "applied": a}
                          for n, (i, a) in enumerate(self.items)]}


@pytest.fixture
def mcp(monkeypatch):
    fake = FakeMcp([("D0004", ["같이 먹는 성분 올리기", "산 브랜드 올리기"]), ("D0012", []), ("D0024", ["목표 성분 올리기"])])
    monkeypatch.setattr(rec, "spike", fake)
    return fake


def test_member_in_the_data_sends_user_id_and_cabinet(mcp):
    recs, source = rec.recommend(Profile(user_id="U0001", taking=["D0008"]), extra_owned=["D0009"], limit=3)
    assert source == "model"
    assert mcp.calls[0] == {"n": 3, "user_id": "U0001", "user_items": ["D0008", "D0009"], "inputs": {}}
    assert [r.item.id for r in recs] == ["D0004", "D0012", "D0024"]


def test_new_member_sends_cabinet_as_user_items(mcp):
    recs, source = rec.recommend(Profile(user_id="not-in-data", taking=["D0008"]))
    assert source == "similar" and "user_id" not in mcp.calls[0] and mcp.calls[0]["user_items"] == ["D0008"]


def test_health_info_only_with_consent(mcp):
    p = Profile(taking=["D0008"], pregnancy="pregnant", allergens=["fish", "soy"], vegan=True)
    rec.recommend(p, goals=["eye"])
    assert mcp.calls[-1]["inputs"] == {"goals": ["goal:eye"]}
    p.health_consent = True
    rec.recommend(p, goals=["eye"])
    assert mcp.calls[-1]["inputs"] == {"goals": ["goal:eye"], "pregnancy": ["pregnant"], "allergies": ["fish", "soy"],
                                       "diet": ["vegan"]}


def test_notes_say_what_spike_applied_in_the_sites_words(mcp):
    p = Profile(taking=["D0008"], allergens=["fish"], health_consent=True)   # 칼슘 (Oakwell)
    recs, _ = rec.recommend(p, goals=["eye"])
    notes = {r.item.id: [n.text for n in r.notes] for r in recs}
    assert notes["D0004"][0] == "칼슘과 함께 먹으면 좋아요"                    # 같이 먹는 성분 올리기
    assert "자주 사시는 브랜드" in notes["D0004"]                             # 산 브랜드 올리기
    assert not any("함께" in t for t in notes["D0012"])                      # 적용한 규칙 없음
    assert any(t.startswith("알레르기 확인") for t in notes["D0012"])        # 주의는 사이트가 직접 (생선)
    assert "목표 · 눈 건강" in notes["D0024"] or any(t.startswith("목표 ·") for t in notes["D0024"])


def test_ingredients_entered_without_a_product_are_dropped_by_the_site(mcp):
    recs, _ = rec.recommend(Profile(taking=["D0008"], taking_ingredients=["omega_3"]), limit=3)
    assert mcp.calls[0]["n"] == 13                                          # 빠질 것을 생각해 더 받는다
    assert [r.item.id for r in recs] == ["D0004", "D0024"]


def test_no_basis_stays_on_the_sites_popular_list(mcp):
    recs, source = rec.recommend(Profile(), limit=5)
    assert source == "popular" and not mcp.calls and len(recs) == 5


@pytest.mark.parametrize("error", [SpikeDown("꺼짐"), SpikeToolError("거절")])
def test_fallback_when_spike_fails(monkeypatch, error):
    monkeypatch.setattr(rec, "spike", FakeMcp(error=error))
    recs, source = rec.recommend(Profile(taking=["D0008"]))
    assert source == "fallback" and recs and "calcium" not in [r.item.main.id for r in recs]
    pairs, source = rec.pairs("D0001", Profile())
    assert source == "fallback" and "vitamin_d" not in [r.item.main.id for r in pairs]
    similar, source = rec.similar_items(["D0001"], Profile())
    assert source == "fallback" and "D0001" not in [r.item.id for r in similar]


def test_pairs_send_the_viewing_item(mcp):
    recs, source = rec.pairs("D0001", Profile(), limit=4)                     # 손님: 보고 있는 상품만
    assert source == "spike" and mcp.calls[0] == {"n": 4, "viewing_item": "D0001", "inputs": {}}
    rec.pairs("D0001", Profile(user_id="U0001", taking=["D0008"]))           # 회원: + user_id, 영양제함
    assert mcp.calls[1]["viewing_item"] == "D0001" and mcp.calls[1]["user_id"] == "U0001"
    assert mcp.calls[1]["user_items"] == ["D0008"]


def test_similar_items_use_purpose_similar(mcp):
    recs, source = rec.similar_items(["D0001", "D0006", "D0001"], Profile(), limit=5)
    assert source == "spike"
    assert mcp.calls[0] == {"n": 5, "purpose": "similar", "user_items": ["D0001", "D0006"], "inputs": {}}


def test_api_lists_carry_their_source(mcp):
    r = client.post("/recommend", json={"profile": {"taking": ["D0008"]}}).json()
    assert r["source"] == "similar" and r["items"][0]["item"]["id"] == "D0004"
    r = client.post("/items/D0001/context", json={"profile": {}}).json()
    assert r["source"] == "spike" and r["pairs"]
    r = client.post("/wishlist/comments", json={"profile": {}, "items": ["D0001"]}).json()
    assert r["source"] == "spike" and r["similar"]
    r = client.post("/cart/check", json={"profile": {}, "items": ["D0001"]}).json()
    assert r["source"] == "similar" and r["adds"]


# ---------- AI 영양 도우미 (사이트의 Claude) ----------
class FakeAgent:
    """A2A 추천 에이전트: replies 를 차례로 돌려준다 (보낸 것은 sent 에)."""

    def __init__(self, *replies):
        self.replies, self.sent = list(replies), []

    def send(self, text, data=None, context_id=None, task_id=None):
        self.sent.append({"text": text, "data": data, "context_id": context_id, "task_id": task_id})
        return self.replies.pop(0)


def block(kind, **kw):
    return SimpleNamespace(type=kind, **kw)


class FakeClaude:
    """Claude: 정해 둔 응답을 차례로 (받은 요청은 requests 에)."""

    def __init__(self, *responses, key="sk-test"):
        self.api_key, self.responses, self.requests = key, list(responses), []
        self.messages = SimpleNamespace(create=self.create)

    def create(self, **kw):
        self.requests.append(kw)
        return SimpleNamespace(content=self.responses.pop(0))


def done(items, text="추천했어요"):
    return AgentReply("completed", text, {"items": [{"item_id": i} for i in items]}, "ctx-1", "task-1")


def test_helper_without_a_key_lets_the_rule_helper_answer():
    h = Helper(rec, engine.doses, FakeAgent(), client=FakeClaude(key=None))
    assert h.chat(Profile(), "눈이 건조해") is None


def test_helper_asks_spike_and_shows_its_items_as_cards():
    agent = FakeAgent(done(["D0024", "D0025"]))
    claude = FakeClaude([block("tool_use", id="t1", name="ask_spike",
                               input={"customer_words": "눈이 건조해", "goal_ids": ["eye", "nope"]})],
                        [block("text", text="「Nordvita Lutein」을 추천해요.")])
    h = Helper(rec, engine.doses, agent, client=claude)
    p = Profile(taking=["D0008"], pregnancy="pregnant", health_consent=True)
    out = h.chat(p, "눈이 건조해", viewing="D0001")
    assert out["reply"].startswith("「Nordvita") and out["goals"] == ["eye"]
    assert [r.item.id for r in out["items"]] == ["D0024", "D0025"]
    assert agent.sent[0]["data"] == {"n": 4, "user_items": ["D0008"],
                                     "inputs": {"goals": ["goal:eye"], "pregnancy": ["pregnant"]}}


def test_spikes_reasons_go_on_the_cards():
    """SPiKE 의 이유는 카드 첫 줄(reason)과 카드 위 요약으로, 사이트 Claude 에게도. 그 카드에는 사이트의 추천 문구를 빼고
    주의 문구만 남긴다. 이유가 없는 상품은 사이트 문구 그대로."""
    reply = AgentReply("completed", "추천했어요", {
        "reason_summary": "드시는 「A」 중심으로 골랐어요",
        "items": [{"item_id": "D0004", "reason": "드시는 「A」에 가까운 제품이에요", "reason_kind": "one"},
                  {"item_id": "D0012", "reason": None, "reason_kind": None}]}, "ctx-1", "task-1")
    claude = FakeClaude([block("tool_use", id="t1", name="ask_spike", input={"customer_words": "추천해 줘"})],
                        [block("text", text="「A」와 가까운 제품이에요.")])
    h = Helper(rec, engine.doses, FakeAgent(reply), client=claude)
    p = Profile(taking=["D0008"], allergens=["fish"], health_consent=True)
    out = h.chat(p, "추천해 줘")
    first, second = out["items"]
    assert first.reason == "드시는 「A」에 가까운 제품이에요" and out["reason_summary"] == "드시는 「A」 중심으로 골랐어요"
    assert all(n.kind == "caution" for n in first.notes)
    assert second.reason is None and second.notes == rec.item_notes("D0012", p)        # 사이트 문구 그대로
    seen = json.loads(claude.requests[1]["messages"][-1]["content"][0]["content"])
    assert seen["reason_summary"] == out["reason_summary"]
    assert [i["reason"] for i in seen["items"]] == ["드시는 「A」에 가까운 제품이에요", None]
    assert "이유에 없는 효능" in h.system


def test_no_summary_without_spikes_cards():
    claude = FakeClaude([block("tool_use", id="t1", name="product_info", input={"item_id": "D0004"})],
                        [block("text", text="이 상품이에요.")])
    out = Helper(rec, engine.doses, FakeAgent(), client=claude).chat(Profile(), "D0004 알려 줘")
    assert out["reason_summary"] is None and out["items"][0].reason is None


def test_helper_rebuilds_the_conversation_from_history():
    claude = FakeClaude([block("text", text="네")])
    h = Helper(rec, engine.doses, FakeAgent(), client=claude)
    hist = [ChatTurn(role="bot", text="안녕하세요"), ChatTurn(role="me", text="잠이 안 와"),
            ChatTurn(role="bot", text="이걸 보세요", items=["D0006", "D0007"])]
    h.chat(Profile(), "1번 자세히", history=hist)
    msgs = claude.requests[0]["messages"]
    assert [m["role"] for m in msgs] == ["user", "assistant", "user"]
    assert "1) D0006" in msgs[1]["content"] and "<customer>\n1번 자세히" in msgs[2]["content"]


def test_site_answers_the_agents_questions():
    h = Helper(rec, engine.doses, FakeAgent())
    text, data = h.site_answer({"needs": ["candidates"], "conditions": "마그네슘 들어간 것"}, Profile(), False)
    assert data["candidates"] and {rec.rules.main(i) for i in data["candidates"]} == {"magnesium"}
    text, data = h.site_answer({"needs": ["candidates"], "conditions": "눈 건강"}, Profile(), False)
    assert {rec.rules.main(i) for i in data["candidates"]} <= rec.ref.goal_ingredients["eye"]
    text, data = h.site_answer({"needs": ["user_items"], "mentions": ["Krill Oil"]}, Profile(), False)
    assert data == {"user_items": ["D0013"]}
    text, data = h.site_answer({"needs": ["user_items"]}, Profile(taking=["D0006"]), False)
    assert data == {"user_items": ["D0006"]}
    assert h.site_answer({"needs": ["user_items"]}, Profile(), False) == (None, None)    # 손님에게 묻는다


def test_a_question_goes_to_the_customer_and_the_answer_to_the_same_task():
    question = AgentReply("input_required", "어떤 제형을 원하세요?", {"needs": ["form"]}, "ctx-1", "task-9")
    agent = FakeAgent(question, done(["D0006"]))
    member = SimpleNamespace(id="m1", cart=[])
    claude = FakeClaude([block("tool_use", id="t1", name="ask_spike", input={"customer_words": "잠 영양제"})],
                        [block("text", text="어떤 제형을 원하세요?")],
                        [block("tool_use", id="t2", name="ask_spike", input={"customer_words": "캡슐"})],
                        [block("text", text="골랐어요")])
    h = Helper(rec, engine.doses, agent, client=claude)
    first = h.chat(Profile(), "잠 영양제", user=member)
    assert first["items"] == [] and h.a2a["m1"]["task_id"] == "task-9"
    hist = [ChatTurn(role="me", text="잠 영양제"), ChatTurn(role="bot", text=first["reply"])]
    second = h.chat(Profile(), "캡슐", history=hist, user=member)
    assert agent.sent[1]["task_id"] == "task-9" and agent.sent[1]["context_id"] == "ctx-1"
    assert [r.item.id for r in second["items"]] == ["D0006"]


def test_a_new_site_chat_starts_a_new_agent_conversation():
    """9-10-4: the agent's conversation is the site chat's: a new chat (no helper answer yet) does not carry it on."""
    agent = FakeAgent(done(["D0006"]), done(["D0007"]))
    member = SimpleNamespace(id="m1", cart=[])
    ask = lambda n: [block("tool_use", id=f"t{n}", name="ask_spike", input={"customer_words": "추천해 줘"})]
    claude = FakeClaude(ask(1), [block("text", text="골랐어요")], ask(2), [block("text", text="골랐어요")])
    h = Helper(rec, engine.doses, agent, client=claude)
    h.chat(Profile(), "추천해 줘", user=member)
    assert h.a2a["m1"]["context_id"] == "ctx-1"
    h.chat(Profile(), "추천해 줘", user=member)                       # a new site chat
    assert agent.sent[1]["context_id"] is None and agent.sent[1]["task_id"] is None


def test_spike_down_is_told_to_claude():
    class Down:
        def send(self, *a, **k):
            raise SpikeDown("꺼짐")
    h = Helper(rec, engine.doses, Down())
    st = {"profile": Profile(), "viewing": None, "user": None, "db": None, "items": [], "goals": [], "table": None,
          "actions": []}
    assert "닿지 않아" in h.tool("ask_spike", {"customer_words": "추천"}, st)["error"]


def test_tools_fill_the_table_and_cards():
    h = Helper(rec, engine.doses, FakeAgent())
    st = {"profile": Profile(), "viewing": "D0004", "user": None, "db": None, "items": [], "goals": [],
          "table": None, "actions": []}
    r = h.tool("compare_products", {"item_a": "D0001", "item_b": "D0004"}, st)
    assert "비교" in r["comparison"] and st["table"]["rows"][0][0] == "브랜드"
    assert [x.item.id for x in st["items"]] == ["D0001", "D0004"]
    assert "로그인" in h.tool("put_in", {"target": "cart", "item_ids": ["D0001"]}, st)["error"]
    assert h.tool("product_info", {"item_id": "NOPE"}, st)["error"]
    assert h.tool("search_products", {"query": "루테인"}, st)["products"]
