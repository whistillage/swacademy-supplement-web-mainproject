"""FastAPI server: `uvicorn app.main:app --reload --port 8000` (from the api folder).

로그인한 요청(Authorization: Bearer <token>)은 회원 DB의 프로필로 추천하고, 로그인하지 않은 요청은 본문의
profile 을 쓴다 (둘러보기).
"""

from contextlib import asynccontextmanager
from datetime import datetime, timezone


from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

import logging

from . import agent, catalog, config, seed
from .auth import DEV_LOGIN, TokenOut, current_user, issue_session, optional_user
from .auth import router as auth_router
from .db import get_db, init_db
from .engine import bundle, helper, images, rec, ref, reviews
from .me import delivered_item_ids, profile_for
from .me import router as me_router
from .oauth import router as oauth_router
from .signup import router as signup_router
from .admin import router as admin_router
from . import payments
from .models import AuthIdentity, Review, User, utcnow
from .schemas import ChatRequest, ItemsRequest, Profile, RecommendRequest


@asynccontextmanager
async def lifespan(_app):
    init_db()
    made = seed.seed_all()                  # 데이터셋 사용자 3명 (AMAZON_DIR/demo_users.json), 없는 사람만
    if made:
        log.info("데이터셋 사용자 회원으로 만듦: %s", ", ".join(made))
    stop = payments.start_refund_worker()    # 테스트 결제 자동 환불 (밀린 것부터)
    yield
    if stop:
        stop.set()


log = logging.getLogger("uvicorn.error")

app = FastAPI(title="영양제 추천 API", version="0.2.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=config.CORS_ORIGINS, allow_methods=["*"], allow_headers=["*"])
app.include_router(auth_router)
app.include_router(signup_router)
app.include_router(oauth_router)
app.include_router(me_router)
app.include_router(admin_router)
app.include_router(payments.router)


def _item(item_id: str):
    it = bundle.by_id.get(item_id)
    if not it:
        raise HTTPException(404, f"unknown item {item_id}")
    return it


def resolve(body_profile: Profile, user: User | None) -> Profile:
    return profile_for(user) if user else body_profile


@app.get("/", include_in_schema=False)
def root():
    """추천 서버 주소를 브라우저로 열었을 때: API 문서로 보낸다 (화면은 웹앱 http://localhost:3000)."""
    from fastapi.responses import RedirectResponse
    return RedirectResponse("/docs")


@app.get("/health")
def health():
    return {"ok": True, "bundle": str(config.BUNDLE_DIR), "model": bundle.manifest.get("modelVersion"),
            "items": len(bundle.items), "users": len(bundle.user_row), "reference": str(config.REFERENCE_DIR),
            "text_vectors": {side: m.get("modelVersion") for side, m in bundle.text_manifests.items()},
            "dataset_reviews": reviews.summary(), "images": images.summary(),
            "spike": {"mcp": config.SPIKE_MCP_URL, "agent": config.SPIKE_AGENT_URL} if config.SPIKE_KEY else None,
            "helper": f"claude ({helper.model})" if helper.ready() else "rules"}


@app.get("/meta")
def meta():
    """Choices for 가입 화면: 건강 목표, 알레르기."""
    return {"goals": [{"id": k, "name": v} for k, v in ref.goals.items()],
            "allergens": [{"id": k, "name": v} for k, v in ref.allergen_names.items()
                          if k in {"shellfish", "fish", "bee", "soy", "milk", "tree_nut", "gluten"}],
            "demo": DEV_LOGIN,           # 개발용 기능(배송 시작 흉내 등)을 화면에 보일지
            "demo_accounts": seed.demo_accounts() if DEV_LOGIN else [],   # 데이터셋 사용자 로그인 버튼
            "usd_krw": config.USD_KRW,       # 가격은 달러로 보이고, 결제는 이 환율의 원화로
            "payments": payments.config()}


@app.post("/auth/demo/{n}", response_model=TokenOut, tags=["auth"])
def demo_login(n: int, db: Session = Depends(get_db)):
    """(개발용) 데이터셋 사용자 n번(1~3)으로 바로 로그인. 이메일·비밀번호로도 로그인할 수 있다 (/meta demo_accounts)."""
    if not DEV_LOGIN:
        raise HTTPException(404, "not found")
    users = seed.reviews.demo_users
    if not 1 <= n <= len(users):
        raise HTTPException(404, "데이터셋 사용자가 없습니다. tools/build_amazon_data.py 를 먼저 실행하세요")
    email = users[n - 1]["email"].lower()
    ident = db.scalar(select(AuthIdentity).where(AuthIdentity.provider == "email", AuthIdentity.provider_user_id == email))
    if not ident:
        seed.seed_all()
        ident = db.scalar(select(AuthIdentity).where(AuthIdentity.provider == "email",
                                                     AuthIdentity.provider_user_id == email))
    ident.last_login_at = utcnow()
    return TokenOut(token=issue_session(db, ident.user), user_id=ident.user_id)


@app.get("/items")
def search(q: str = "", limit: int = Query(20, ge=1, le=500), offset: int = Query(0, ge=0), ingredient: str = "",
           target: str = "", sort: str = ""):
    """상품 검색·목록: 검색어(이름·브랜드·성분, 띄어쓰기 무시), 성분 ID, 대상(성인·어린이…)으로 거르고
    sort(popular·reviews·rating·price_low·price_high)로 전체를 정렬한 뒤 offset 부터 limit 개."""
    page, _ = catalog.find(q.strip(), ingredient, target, sort, offset, limit)
    return [rec.item_out(it) for it in page]


@app.get("/items/facets")
def item_facets():
    """필터 목록: 상품이 있는 성분(상품 많은 순, count 포함)과 대상. 상품이 없는 필터는 오지 않는다."""
    return catalog.facets()


@app.get("/items/{item_id}")
def item(item_id: str):
    it = _item(item_id)
    return {"item": rec.item_out(it), "cautions": rec.cautions_text(item_id)}


@app.post("/items/{item_id}/context")
def item_context(item_id: str, body: RecommendRequest, user: User | None = Depends(optional_user)):
    """상품 상세: 추천 이유·성분 겹침·주의 + 함께 먹으면 좋은 영양제 (source: spike / fallback = 대체 목록)."""
    _item(item_id)
    profile = resolve(body.profile, user)
    pairs, source = rec.pairs(item_id, profile, limit=body.limit or 8)
    return {"notes": rec.item_notes(item_id, profile), "pairs": pairs, "source": source}


@app.get("/ranking")
def ranking(limit: int = Query(10, ge=1, le=200), offset: int = Query(0, ge=0), ingredient: str = "", target: str = ""):
    """인기 순위. 성분·대상을 고르면 그 안에서의 순위 (상품을 고른 사람이 직접 거른 것이라 대상 제한 규칙은 쓰지 않는다)."""
    if not ingredient and not target:
        return rec.ranking(offset + limit)[offset:]
    page, _ = catalog.find("", ingredient, target, "popular", offset, limit)
    return [{"item": rec.item_out(it), "score": 0.0, "notes": []} for it in page]


@app.post("/recommend")
def recommend(body: RecommendRequest, user: User | None = Depends(optional_user)):
    items, source = rec.recommend(resolve(body.profile, user), goals=body.goals, extra_owned=body.extra_owned,
                                  limit=body.limit)
    return {"source": source, "items": items}


@app.post("/cart/check")
def cart_check(body: ItemsRequest, user: User | None = Depends(optional_user)):
    """장바구니: 상품별 알림(성분 겹침·알레르기) + 함께 사면 좋은 영양제 (장바구니 = 산 상품처럼, 기타 1-8).
    로그인했으면 본문의 items 대신 DB의 장바구니를 쓴다."""
    profile = resolve(body.profile, user)
    items = [c.item_id for c in user.cart if c.item_id in bundle.by_id] if user else body.items
    for i in items:
        _item(i)
    notes = {i: [n for n in rec.item_notes(i, profile, extra_owned=items) if n.kind == "caution"] for i in items}
    adds, source = rec.recommend(profile, extra_owned=items, limit=4) if items else ([], "")
    return {"notes": notes, "adds": adds, "source": source}


@app.post("/wishlist/comments")
def wishlist(body: ItemsRequest, user: User | None = Depends(optional_user)):
    """관심 상품마다 AI 한마디 + 관심 상품과 비슷한 상품 (source: spike / fallback = 대체 목록)."""
    profile = resolve(body.profile, user)
    items = [w.item_id for w in user.wishlist if w.item_id in bundle.by_id] if user else body.items
    similar, source = rec.similar_items(items, profile, limit=5) if items else ([], "")
    return {"comments": {i: rec.item_notes(i, profile) for i in items if i in bundle.by_id},
            "similar": similar, "source": source}


@app.post("/agent/chat")
def chat(body: ChatRequest, user: User | None = Depends(optional_user), db: Session = Depends(get_db)):
    """AI 영양 도우미. 답: reply(글), items(상품), goals, table(표: 리뷰 요약·섭취량·비교), actions(담아 준 것).
    사이트의 Claude(chat_claude.py)가 답하고, Claude 를 쓸 수 없으면 규칙 도우미(agent.py)가 답한다."""
    if body.viewing:
        _item(body.viewing)
    profile, recent = resolve(body.profile, user), [i for i in body.recent if i in bundle.by_id]
    out = helper.chat(profile, body.message, body.viewing, body.history, user=user, db=db if user else None,
                      recent=recent)
    if out is None:                    # Claude 를 쓸 수 없음 (키 없음, API 고장): 규칙 도우미
        out = agent.chat(rec, profile, body.message, body.viewing, body.history, user=user,
                         db=db if user else None, recent=recent)
    return out


# ---------- 리뷰 (DB) ----------
class ReviewIn(BaseModel):
    rating: int = Field(ge=1, le=5)
    text: str = Field(min_length=1, max_length=2000)


class ReviewOut(BaseModel):
    id: str
    item_id: str
    author: str
    rating: int
    text: str
    created_at: datetime
    updated_at: datetime
    mine: bool
    source: str = "member"          # member: 이 서비스 회원 / amazon: 데이터셋(아마존) 리뷰
    title: str | None = None
    verified: bool = False          # 아마존 구매 인증
    helpful: int = 0                # 아마존 '도움이 됨' 수


def mask(name: str | None) -> str:
    """리뷰 작성자 이름 가리기: 김지은 -> 김*은."""
    if not name:
        return "회원"
    return name if len(name) < 2 else name[0] + "*" * max(1, len(name) - 2) + (name[-1] if len(name) > 2 else "")


def review_out(r: Review, me: User | None) -> ReviewOut:
    return ReviewOut(id=r.id, item_id=r.item_id, author=r.user.nickname or mask(r.user.name), rating=r.rating, text=r.text,
                     created_at=r.created_at, updated_at=r.updated_at, mine=bool(me and me.id == r.user_id))


def amazon_out(r) -> ReviewOut:
    t = datetime.fromtimestamp(r.ts / 1000, tz=timezone.utc)
    return ReviewOut(id=r.id, item_id=r.item_id, author="아마존 구매자 " + r.user_id[-4:].upper(), rating=r.rating,
                     text=r.text, created_at=t, updated_at=t, mine=False, source="amazon", title=r.title or None,
                     verified=r.verified, helpful=r.helpful)


@app.get("/items/{item_id}/reviews", response_model=list[ReviewOut])
def list_reviews(item_id: str, limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0),
                 sort: str = Query("recent", pattern="^(recent|rating_high|rating_low)$"),
                 user: User | None = Depends(optional_user), db: Session = Depends(get_db)):
    """회원 리뷰 다음에 데이터셋의 아마존 리뷰 (각각 sort 순서). 상품에 따라 수천 개라 limit/offset 으로 나눠 받는다.
    sort: recent 최신순, rating_high 별점 높은순, rating_low 별점 낮은순."""
    _item(item_id)
    order = {"rating_high": (Review.rating.desc(), Review.created_at.desc()),
             "rating_low": (Review.rating.asc(), Review.created_at.desc())}.get(sort, (Review.created_at.desc(),))
    members = [review_out(r, user) for r in
               db.scalars(select(Review).where(Review.item_id == item_id).order_by(*order))]
    out = members[offset:offset + limit]
    rest = limit - len(out)
    if rest > 0:
        out += [amazon_out(r) for r in reviews.page(item_id, rest, max(0, offset - len(members)), sort)]
    return out


class ReviewSummary(BaseModel):
    count: int
    avg: float | None
    dist: list[int]                 # 1★ .. 5★
    members: int                    # 그중 이 서비스 회원이 쓴 리뷰
    amazon: int                     # 그중 데이터셋 아마존 리뷰


@app.get("/items/{item_id}/reviews/summary", response_model=ReviewSummary)
def review_summary(item_id: str, db: Session = Depends(get_db)):
    _item(item_id)
    st = reviews.of(item_id)
    dist, total = list(st.dist), st.rating_sum
    ratings = db.scalars(select(Review.rating).where(Review.item_id == item_id)).all()
    for r in ratings:
        dist[r - 1] += 1
        total += r
    n = st.count + len(ratings)
    return ReviewSummary(count=n, avg=round(total / n, 2) if n else None, dist=dist, members=len(ratings),
                         amazon=st.count)


@app.get("/items/{item_id}/reviews/aspects")
def review_aspects(item_id: str, db: Session = Depends(get_db)):
    """리뷰 요약: 주제별(효과·부작용·맛…) 언급과 좋게 말한 비율, 자주 나온 표현. 회원 후기(한국어)도 함께 센다."""
    _item(item_id)
    from . import review_digest
    members = db.scalars(select(Review).where(Review.item_id == item_id)).all()
    return review_digest.digest(rec, item_id, [(r.rating, r.text) for r in members])


class ReviewStatus(BaseModel):
    can_write: bool
    reason: str          # login / not_delivered / already / ok


@app.get("/items/{item_id}/review-status", response_model=ReviewStatus)
def review_status(item_id: str, user: User | None = Depends(optional_user), db: Session = Depends(get_db)):
    """상품 상세에서 '후기 쓰기'를 보여 줄지: 로그인 + 배송완료 주문에 있음 + 아직 안 씀."""
    _item(item_id)
    if not user:
        return ReviewStatus(can_write=False, reason="login")
    if db.scalar(select(Review).where(Review.item_id == item_id, Review.user_id == user.id)):
        return ReviewStatus(can_write=False, reason="already")
    if item_id not in delivered_item_ids(db, user):
        return ReviewStatus(can_write=False, reason="not_delivered")
    return ReviewStatus(can_write=True, reason="ok")


@app.post("/items/{item_id}/reviews", response_model=ReviewOut, status_code=201)
def add_review(item_id: str, body: ReviewIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    _item(item_id)
    if item_id not in delivered_item_ids(db, user):      # 구매 후기만: 배송이 끝난 주문에 있는 상품
        raise HTTPException(403, "배송이 완료된 상품만 후기를 쓸 수 있어요. 주문 내역에서 '받았어요'를 눌러 주세요.")
    if db.scalar(select(Review).where(Review.item_id == item_id, Review.user_id == user.id)):
        raise HTTPException(409, "이미 리뷰를 쓴 상품입니다. 수정해 주세요.")
    r = Review(user_id=user.id, item_id=item_id, rating=body.rating, text=body.text.strip())
    db.add(r)
    db.commit()
    db.refresh(r)
    return review_out(r, user)


def _own_review(db: Session, item_id: str, review_id: str, user: User) -> Review:
    r = db.get(Review, review_id)
    if not r or r.item_id != item_id:
        raise HTTPException(404, "review not found")
    if r.user_id != user.id:
        raise HTTPException(403, "내 리뷰만 고칠 수 있습니다")
    return r


@app.put("/items/{item_id}/reviews/{review_id}", response_model=ReviewOut)
def edit_review(item_id: str, review_id: str, body: ReviewIn, user: User = Depends(current_user),
                db: Session = Depends(get_db)):
    r = _own_review(db, item_id, review_id, user)
    r.rating, r.text = body.rating, body.text.strip()
    db.commit()
    db.refresh(r)
    return review_out(r, user)


@app.delete("/items/{item_id}/reviews/{review_id}", status_code=204)
def delete_review(item_id: str, review_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.delete(_own_review(db, item_id, review_id, user))
    db.commit()
