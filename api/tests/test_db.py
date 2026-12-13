"""회원 DB: 가입·로그인, 건강 정보 동의, 영양제함·관심·장바구니·주문, 리뷰 권한, 탈퇴."""

import uuid

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:      # runs lifespan -> init_db
        yield c


def form(**kw):
    """가입 화면이 한 번에 보내는 값."""
    return {"email": f"{uuid.uuid4().hex[:8]}@example.com", "password": "password123", "agree_terms": True,
            "name": "김지은", "nickname": "n" + uuid.uuid4().hex[:8], "sex": "female", "birth_date": "1994-05-12", **kw}


def signup(client, name="김지은"):
    r = client.post("/auth/signup", json=form(name=name))
    assert r.status_code == 201
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_email_signup_login_logout(client):
    email = f"{uuid.uuid4().hex[:8]}@example.com"
    assert client.post("/auth/signup", json=form(email=email, agree_terms=False)).status_code == 422   # 약관 필수
    assert client.post("/auth/signup", json=form(email=email, password=None)).status_code == 422       # 비번 필수
    assert client.post("/auth/signup", json=form(email=email, name="")).status_code == 422              # 이름 필수
    assert client.post("/auth/signup", json=form(email=email)).status_code == 201
    assert client.post("/auth/signup", json=form(email=email)).status_code == 409
    assert client.post("/auth/email/login", json={"email": email, "password": "wrong-pass"}).status_code == 401
    tok = client.post("/auth/email/login", json={"email": email.upper(), "password": "password123"}).json()["token"]
    h = {"Authorization": f"Bearer {tok}"}
    assert client.get("/me", headers=h).json()["providers"] == ["email"]
    assert client.post("/auth/logout", headers=h).status_code == 204
    assert client.get("/me", headers=h).status_code == 401


def test_social_first_login_is_not_a_member_until_signup(client):
    pid = uuid.uuid4().hex
    a = client.post("/auth/dev/kakao", json={"provider_user_id": pid, "name": "카카오"}).json()
    assert a["is_new"] and a["token"] is None and a["signup_ticket"] and a["provider"] == "kakao"
    t = client.get(f"/auth/signup/{a['signup_ticket']}").json()
    assert t["provider"] == "kakao" and t["name"] == "카카오"
    # 가입 화면을 안 내고 다시 로그인해도 여전히 회원이 아니다
    again = client.post("/auth/dev/kakao", json={"provider_user_id": pid}).json()
    assert again["token"] is None and again["signup_ticket"]
    assert client.get(f"/auth/signup/{a['signup_ticket']}").status_code == 410      # 앞의 대기표는 무효
    r = client.post("/auth/signup", json=form(ticket=again["signup_ticket"], password=None))
    assert r.status_code == 201
    me = client.get("/me", headers={"Authorization": f"Bearer {r.json()['token']}"}).json()
    assert me["providers"] == ["kakao"] and me["email"] and me["sex"] == "female"
    b = client.post("/auth/dev/kakao", json={"provider_user_id": pid}).json()
    assert b["token"] and not b["is_new"] and b["user_id"] == me["id"]
    assert client.post("/auth/signup", json=form(ticket=again["signup_ticket"])).status_code == 410  # 일회용


def test_social_signup_cancel(client):
    a = client.post("/auth/dev/naver", json={"provider_user_id": uuid.uuid4().hex}).json()
    assert client.delete(f"/auth/signup/{a['signup_ticket']}").status_code == 204
    assert client.get(f"/auth/signup/{a['signup_ticket']}").status_code == 410


def test_link_social_to_existing_email_account(client):
    email = f"{uuid.uuid4().hex[:8]}@example.com"
    h = {"Authorization": f"Bearer {client.post('/auth/signup', json=form(email=email)).json()['token']}"}
    pid = uuid.uuid4().hex
    a = client.post("/auth/dev/google", json={"provider_user_id": pid}).json()
    # 같은 이메일로 또 가입하려 하면 연결하라고 알려 준다
    assert client.post("/auth/signup", json=form(ticket=a["signup_ticket"], email=email)).status_code == 409
    assert client.post("/auth/link", json={"ticket": a["signup_ticket"]}).status_code == 401      # 로그인 필요
    me = client.post("/auth/link", headers=h, json={"ticket": a["signup_ticket"]}).json()
    assert sorted(me["providers"]) == ["email", "google"]
    b = client.post("/auth/dev/google", json={"provider_user_id": pid}).json()
    assert b["token"] and b["user_id"] == me["id"]


def test_demo_member_logs_in_directly(client):
    r = client.post("/auth/dev/kakao", json={"provider_user_id": "demo-x", "name": "데모", "model_user_id": "demo_d3"}).json()
    assert r["token"] and client.get("/me", headers={"Authorization": f"Bearer {r['token']}"}).json()["model_user_id"] == "demo_d3"


def test_profile_and_health_consent(client):
    h = signup(client)
    me = client.patch("/me", headers=h, json={"sex": "male", "birth_date": "1990-01-02"}).json()
    assert me["sex"] == "male" and me["health"] is None
    me = client.put("/me/health", headers=h, json={"consent": True, "allergens": ["fish"], "pregnancy": "none"}).json()
    assert me["health"]["allergens"] == ["fish"]
    assert client.put("/me/health", headers=h, json={"consent": True, "allergens": ["cat"]}).status_code == 422
    me = client.put("/me/health", headers=h, json={"consent": False}).json()     # 철회하면 지운다
    assert me["health"] is None
    assert client.put("/me/goals", headers=h, json={"goals": ["bone", "eye"]}).json()["goals"] == ["bone", "eye"]
    assert client.put("/me/goals", headers=h, json={"goals": ["nope"]}).status_code == 422


def test_cabinet_drives_recommendations(client):
    h = signup(client)
    client.put("/me/cabinet/D0008", headers=h, json={"days_per_pack": 90, "reorder_alert": True})
    cab = client.get("/me/cabinet", headers=h).json()
    assert cab[0]["item"]["id"] == "D0008" and cab[0]["days_left"] == 90 and cab[0]["reorder_alert"]
    # 로그인한 요청은 본문 profile 이 비어 있어도 DB 영양제함으로 추천한다
    recs = client.post("/recommend", headers=h, json={"profile": {}}).json()
    assert recs["source"] == "fallback"                          # SPiKE 없이 (test_spike.py)
    assert all(r["item"]["main"]["id"] != "calcium" for r in recs["items"])
    assert client.put("/me/cabinet/NOPE", headers=h, json={}).status_code == 404


ADDR = {"recipient": "김지은", "phone": "010-1234-5678", "zipcode": "06236", "address1": "서울 강남구 테헤란로 1",
        "address2": "101호"}


def buy(client, h, *items, deliver=True):
    """장바구니에 담고 주문하고 (원하면) 받았어요까지."""
    for i in items:
        client.put(f"/me/cart/{i}", headers=h, json={"qty": 1})
    o = client.post("/me/orders", headers=h, json={"address": ADDR}).json()
    if deliver:
        o = client.post(f"/me/orders/{o['id']}/confirm", headers=h).json()
    return o


def test_cart_order_moves_to_cabinet(client):
    h = signup(client)
    client.put("/me/cart/D0001", headers=h, json={"qty": 1})
    client.put("/me/cart/D0001", headers=h, json={"qty": 2, "add": True})
    client.put("/me/cart/D0004", headers=h, json={"qty": 1})
    cart = client.get("/me/cart", headers=h).json()
    assert {c["item"]["id"]: c["qty"] for c in cart} == {"D0001": 3, "D0004": 1}
    assert client.post("/me/orders", headers=h, json={"add_to_cabinet": True}).status_code == 422   # 배송지 필수
    order = client.post("/me/orders", headers=h, json={"address": ADDR, "memo": "문 앞에 두세요"}).json()
    assert len(order["lines"]) == 2 and order["status"] == "paid" and order["address"]["recipient"] == "김지은"
    assert client.get("/me/cart", headers=h).json() == []
    assert {c["item"]["id"] for c in client.get("/me/cabinet", headers=h).json()} == {"D0001", "D0004"}
    assert client.get("/me/address", headers=h).json()["address1"] == ADDR["address1"]          # 기본 배송지 저장
    assert client.post("/me/orders", headers=h, json={"address": ADDR}).status_code == 400


def test_order_history_cancel_confirm_reorder(client):
    h, other = signup(client), signup(client)
    o1 = buy(client, h, "D0001", deliver=False)
    o2 = buy(client, h, "D0004", deliver=False)
    listed = client.get("/me/orders", headers=h).json()
    assert [o["id"] for o in listed] == [o2["id"], o1["id"]]                     # 최근 주문 먼저
    assert client.get(f"/me/orders/{o1['id']}", headers=other).status_code == 404   # 남의 주문
    c = client.post(f"/me/orders/{o1['id']}/cancel", headers=h).json()
    assert c["status"] == "cancelled" and not c["can_cancel"] and not c["can_confirm"]
    assert client.post(f"/me/orders/{o1['id']}/confirm", headers=h).status_code == 409
    s = client.post(f"/me/orders/{o2['id']}/ship", headers=h).json()             # 개발용 배송 시작
    assert s["status"] == "shipping" and not s["can_cancel"]
    assert client.post(f"/me/orders/{o2['id']}/cancel", headers=h).status_code == 409
    d = client.post(f"/me/orders/{o2['id']}/confirm", headers=h).json()
    assert d["status"] == "delivered" and d["delivered_at"]
    assert client.post(f"/me/orders/{o2['id']}/reorder", headers=h).status_code == 204
    assert [c["item"]["id"] for c in client.get("/me/cart", headers=h).json()] == ["D0004"]


def test_wishlist(client):
    h = signup(client)
    client.put("/me/wishlist/D0004", headers=h)
    client.put("/me/wishlist/D0004", headers=h)            # 두 번 넣어도 하나
    assert [i["id"] for i in client.get("/me/wishlist", headers=h).json()] == ["D0004"]
    body = client.post("/wishlist/comments", headers=h, json={"items": []}).json()
    assert "D0004" in body["comments"]
    client.delete("/me/wishlist/D0004", headers=h)
    assert client.get("/me/wishlist", headers=h).json() == []


def test_reviews_only_after_delivery(client):
    a, b = signup(client, "김지은"), signup(client, "박민수")
    assert client.get("/items/D0001/review-status", headers=a).json()["reason"] == "not_delivered"
    assert client.post("/items/D0001/reviews", headers=a, json={"rating": 5, "text": "좋아요"}).status_code == 403
    o = buy(client, a, "D0001", deliver=False)
    assert client.post("/items/D0001/reviews", headers=a, json={"rating": 5, "text": "좋아요"}).status_code == 403  # 아직 배송 전
    client.post(f"/me/orders/{o['id']}/confirm", headers=a)
    assert client.get("/items/D0001/review-status", headers=a).json()["can_write"]
    assert [x["item"]["id"] for x in client.get("/me/reviewable", headers=a).json()] == ["D0001"]
    r = client.post("/items/D0001/reviews", headers=a, json={"rating": 5, "text": "좋아요"}).json()
    assert r["author"] == client.get("/me", headers=a).json()["nickname"] and r["mine"]
    assert client.get("/me/reviewable", headers=a).json() == []
    assert client.get(f"/me/orders/{o['id']}", headers=a).json()["lines"][0]["reviewed"]
    assert client.get("/items/D0001/review-status", headers=a).json()["reason"] == "already"
    assert client.get("/me/reviews", headers=a).json()[0]["item_id"] == "D0001"
    assert client.post("/items/D0001/reviews", headers=a, json={"rating": 4, "text": "또"}).status_code == 409
    assert client.put(f"/items/D0001/reviews/{r['id']}", headers=b, json={"rating": 1, "text": "x"}).status_code == 403
    assert client.post("/items/D0001/reviews", json={"rating": 5, "text": "익명"}).status_code == 401
    assert client.put(f"/items/D0001/reviews/{r['id']}", headers=a, json={"rating": 4, "text": "괜찮아요"}).json()["rating"] == 4
    listed = client.get("/items/D0001/reviews", headers=b).json()
    assert any(x["id"] == r["id"] and not x["mine"] for x in listed)
    assert client.delete(f"/items/D0001/reviews/{r['id']}", headers=a).status_code == 204


def test_withdraw_deletes_everything(client):
    h = signup(client)
    client.put("/me/health", headers=h, json={"consent": True, "allergens": ["soy"]})
    client.put("/me/cabinet/D0001", headers=h, json={})
    buy(client, h, "D0004")
    client.post("/items/D0004/reviews", headers=h, json={"rating": 3, "text": "보통"})
    client.put("/me/cart/D0004", headers=h, json={"qty": 1})
    assert client.delete("/me", headers=h).status_code == 204
    assert client.get("/me", headers=h).status_code == 401
    assert client.get("/items/D0004/reviews").json() == []
    from sqlalchemy import func, select

    from app.db import SessionLocal
    from app.models import Address, CabinetItem, CartItem, HealthProfile, Order, Review, User
    with SessionLocal() as db:
        orphan = [db.scalar(select(func.count()).select_from(m).where(~m.user_id.in_(select(User.id))))
                  for m in (CabinetItem, CartItem, HealthProfile, Review, Order, Address)]
        assert orphan == [0, 0, 0, 0, 0, 0]


def test_old_half_made_social_account_must_sign_up(client):
    """예전 방식으로 간편로그인만 하고 정보를 안 낸 계정: 로그인되지 않고 가입 화면부터 다시."""
    from app.db import SessionLocal
    from app.models import AuthIdentity, User

    pid = uuid.uuid4().hex
    with SessionLocal() as db:
        u = User(name="반쪽")
        db.add(u)
        db.flush()
        db.add(AuthIdentity(user_id=u.id, provider="naver", provider_user_id=pid))
        db.commit()
        uid = u.id
    r = client.post("/auth/dev/naver", json={"provider_user_id": pid}).json()
    assert r["token"] is None and r["signup_ticket"]
    with SessionLocal() as db:
        assert db.get(User, uid) is None


def test_social_prefill_and_existing_account_hint(client):
    email = f"{uuid.uuid4().hex[:8]}@example.com"
    client.post("/auth/signup", json=form(email=email))
    a = client.post("/auth/dev/naver", json={"provider_user_id": uuid.uuid4().hex, "name": "네이버", "email": email.upper(),
                                              "sex": "female", "birth": "1994-05-12"}).json()
    t = client.get(f"/auth/signup/{a['signup_ticket']}").json()
    assert t["name"] == "네이버" and t["email"] == email and t["sex"] == "female" and t["birth_date"] == "1994-05-12"
    assert t["existing"] == email[:2] + "***@example.com"      # 같은 이메일 회원: 가린 이메일로 안내만
    b = client.post("/auth/dev/kakao", json={"provider_user_id": uuid.uuid4().hex, "email": "new@example.com", "birth": "bad"}).json()
    t2 = client.get(f"/auth/signup/{b['signup_ticket']}").json()
    assert t2["existing"] is None and t2["birth_date"] is None


def test_nickname_rules(client):
    taken = "영양왕" + uuid.uuid4().hex[:3]
    h = {"Authorization": f"Bearer {client.post('/auth/signup', json=form(nickname=taken)).json()['token']}"}
    assert client.post("/auth/signup", json=form(nickname=taken.upper())).status_code == 409        # 대소문자 무시 중복
    assert client.post("/auth/signup", json=form(nickname="a")).status_code == 422                  # 너무 짧음
    assert client.post("/auth/signup", json=form(nickname="공백 있음")).status_code == 422
    assert client.get("/auth/nickname-check", params={"nickname": taken}).json() == {"ok": False, "reason": "이미 쓰고 있는 닉네임이에요"}
    assert client.get("/auth/nickname-check", params={"nickname": taken}, headers=h).json()["ok"]   # 내 닉네임
    assert client.get("/auth/nickname-check", params={"nickname": "새닉_" + uuid.uuid4().hex[:4]}).json()["ok"]
    other = signup(client)
    assert client.patch("/me", headers=other, json={"nickname": taken}).status_code == 409
    new = "바뀐닉" + uuid.uuid4().hex[:3]
    assert client.patch("/me", headers=h, json={"nickname": new}).json()["nickname"] == new
    a = client.post("/auth/dev/kakao", json={"provider_user_id": uuid.uuid4().hex, "nickname": "카톡별명"}).json()
    assert client.get(f"/auth/signup/{a['signup_ticket']}").json()["nickname"] == "카톡별명"
