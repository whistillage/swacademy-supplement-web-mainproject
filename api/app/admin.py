"""(개발용) 지금 서버가 쓰는 데이터와 DB 를 들여다보기: /admin/... , 웹앱 /admin/data 화면.

DEV_LOGIN=1 일 때만 열린다 (운영 DEV_LOGIN=0 에서는 404). 회원 정보가 보이므로 운영에 켜 두지 않는다.
비밀번호 해시·로그인 토큰 해시 칸은 가린다.

  GET /admin/overview                    데이터 출처(번들·텍스트 벡터·reference·아마존) + DB 두 개의 테이블과 행 수
  GET /admin/db/{db}/{table}?limit&offset&q   행 보기. db = service (회원 DB) | amazon (리뷰 DB). q = 아무 칸에 든 글자
                                              (리뷰 DB reviews 는 본문이 원본 파일에 있어 q = 상품 ID 로만 찾는다)
"""

import json
import sqlite3
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import inspect, text

from . import config
from .auth import DEV_LOGIN
from .db import DATABASE_URL, engine
from .engine import bundle, images, ref, reviews

router = APIRouter(prefix="/admin", tags=["admin (개발용)"])

HIDDEN = {"password_hash", "token_hash"}
TABLE_NOTES = {
    # 회원 DB (models.py)
    "users": "회원. model_user_id 가 있으면 학습 데이터의 사용자 (데이터셋 계정)",
    "auth_identities": "로그인 수단 (email·kakao·naver·google)",
    "sessions": "로그인 토큰 (해시만 저장)",
    "health_profiles": "건강 정보 (민감정보, 동의한 회원만)",
    "user_goals": "건강 목표",
    "cabinet_items": "내 영양제함 (추천에서 '산 상품'처럼 쓰임)",
    "cabinet_ingredients": "제품 없이 성분만 입력한 영양제함",
    "wishlist_items": "관심",
    "cart_items": "장바구니",
    "addresses": "기본 배송지",
    "orders": "주문 (결제내역). pending=결제 대기, refunded=테스트 결제 환불됨",
    "order_items": "주문에 든 상품 (unit_price = 주문할 때 원화 가격)",
    "payments": "결제 시도 (KG이니시스): 승인·자동 환불 시각, 가린 카드번호",
    "reviews": "리뷰. 회원 DB 에서는 회원이 쓴 것, 리뷰 DB 에서는 데이터셋(아마존) 리뷰",
    "oauth_states": "소셜 로그인 왕복 중 잠깐 쓰는 값",
    "signup_tickets": "가입 화면을 아직 안 낸 소셜 로그인",
    "alembic_version": "DB 구조 버전 (마이그레이션)",
    # 리뷰 DB (amazon_build.py)
    "item_stats": "상품별 리뷰 수·별점 합·별점별 수",
    "items": "번들 상품 행 번호 → 상품 ID",
    "sources": "리뷰 본문을 읽는 원본 파일 (interactions.jsonl)",
    "user_reviews": "학습 데이터 사용자의 리뷰 (user = user_id 해시). 데이터셋 계정 고를 때·만들 때 씀",
}


def _guard():
    if not DEV_LOGIN:
        raise HTTPException(404, "not found")


def _amazon_db() -> sqlite3.Connection | None:
    path = config.AMAZON_DIR / "reviews.sqlite"
    return sqlite3.connect(f"file:{path}?mode=ro", uri=True) if path.exists() else None


def _size(path: Path | None) -> int | None:
    return path.stat().st_size if path and path.exists() else None


def _service_tables() -> list[dict]:
    insp = inspect(engine)
    out = []
    with engine.connect() as conn:
        for name in sorted(insp.get_table_names()):
            cols = [c["name"] for c in insp.get_columns(name)]
            n = conn.execute(text(f'SELECT COUNT(*) FROM "{name}"')).scalar()
            out.append({"name": name, "rows": n, "columns": cols, "note": TABLE_NOTES.get(name, "")})
    return out


def _amazon_tables() -> list[dict]:
    db = _amazon_db()
    if not db:
        return []
    out = []
    with db:
        for (name,) in db.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"):
            cols = [r[1] for r in db.execute(f'PRAGMA table_info("{name}")')]
            n = db.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()[0]
            out.append({"name": name, "rows": n, "columns": cols, "note": TABLE_NOTES.get(name, "")})
    db.close()
    return out


@router.get("/overview")
def overview():
    _guard()
    m = bundle.manifest
    build_info = config.AMAZON_DIR / "build.json"
    db_path = Path(DATABASE_URL.removeprefix("sqlite:///")) if DATABASE_URL.startswith("sqlite") else None
    return {
        "sources": [
            {"name": "모델 번들 (SPiKE export)", "path": str(config.BUNDLE_DIR),
             "version": m.get("modelVersion"),
             "detail": f"상품 {len(bundle.items):,} · 사용자 {len(bundle.user_row):,} · 벡터 {m.get('dim')}차원 · "
                       f"KG 관계 {len({r for it in bundle.items for r in it.rel}):,}종"
                       + (" · 데모 번들 (가짜 상품)" if config.BUNDLE_DIR == config.DEMO_BUNDLE_DIR else "")},
            {"name": "상품 텍스트 벡터", "path": str(config.TEXT_ITEM_DIR or "쓰지 않음"),
             "version": bundle.text_manifests.get("item", {}).get("modelVersion"),
             "detail": "버전 확인만 (비슷한 상품은 SPiKE 학습 벡터만)" if bundle.item_text is not None else ""},
            {"name": "SPiKE 추천 서버", "path": config.SPIKE_MCP_URL if config.SPIKE_KEY else "쓰지 않음 (SPIKE_KEY 없음)",
             "version": None, "detail": f"추천 에이전트 {config.SPIKE_AGENT_URL}" if config.SPIKE_KEY else ""},
            {"name": "사용자 텍스트 벡터", "path": str(config.TEXT_USER_DIR or "쓰지 않음"),
             "version": bundle.text_manifests.get("user", {}).get("modelVersion"), "detail": "버전 확인만"},
            {"name": "후처리 표 (reference)", "path": str(config.REFERENCE_DIR), "version": None,
             "detail": f"성분 {len(ref.ingredients):,} · 건강 목표 {len(ref.goals)} · DSLD 라벨 상품 "
                       f"{len(ref.item_doses):,} · 알레르기 라벨 상품 {len(ref.item_allergens):,}"},
            {"name": "KG 에서 빠져 되살린 성분 (규칙 전용)", "path": "", "version": None,
             "detail": (", ".join(bundle.restored.get("ingredients", [])) or "없음")
                       + (f" · 성분 추가 {bundle.restored.get('contains_added', 0):,}개 상품, 주성분 지정 "
                          f"{bundle.restored.get('main_set', 0):,}개" if bundle.restored.get("ingredients") else "")},
            {"name": "상품 이미지·가격", "path": str(images.path), "version": None,
             "detail": {"loaded": f"이미지 {len(images.urls):,}개, 가격 {len(images.prices):,}개 (달러) + 분류별 중간값 예상가 "
                                  f"{len(images.estimated):,}개 · 환율 1달러={config.USD_KRW:,.0f}원",
                        "images_only": f"이미지 {len(images.urls):,}개 (예전 파일), 가격은 아직 없음",
                        "fetching": f"모으는 중 ({config.AMAZON_META})",
                        "failed": f"실패: {images.error}"}.get(images.status, "없음 (알약 그림)")},
            {"name": "아마존 원본 리뷰 (interactions.jsonl)", "path": str(config.AMAZON_RAW or "없음"), "version": None,
             "detail": f"{_size(config.AMAZON_RAW) / 2**30:.2f} GB" if _size(config.AMAZON_RAW) else ""},
        ],
        "databases": [
            {"id": "service", "name": "회원 DB", "path": str(db_path or DATABASE_URL.split("@")[-1]),
             "size": _size(db_path), "kind": "SQLite" if db_path else "PostgreSQL",
             "note": "가입·로그인·영양제함·관심·장바구니·주문·회원 리뷰. 웹에서 바뀜", "tables": _service_tables()},
            {"id": "amazon", "name": "리뷰 DB (데이터셋)", "path": str(config.AMAZON_DIR / "reviews.sqlite"),
             "size": _size(config.AMAZON_DIR / "reviews.sqlite"), "kind": "SQLite (읽기 전용)",
             "note": "interactions.jsonl 에서 번들 상품 리뷰의 색인(상품·사용자·별점·시각·원본 위치). "
                     "본문은 원본 파일에서 읽음. 서버가 바꾸지 않음",
             "build": json.loads(build_info.read_text(encoding="utf-8")) if build_info.exists() else None,
             "tables": _amazon_tables()},
        ],
        "demo_users": reviews.demo_users and [
            {k: u[k] for k in ("email", "nickname", "model_user_id")} for u in reviews.demo_users],
    }


@router.get("/db/{db_id}/{table}")
def rows(db_id: str, table: str, limit: int = Query(50, ge=1, le=500), offset: int = Query(0, ge=0),
         q: str = Query("", max_length=100)):
    _guard()
    tables = {t["name"]: t for t in (_service_tables() if db_id == "service" else
                                     _amazon_tables() if db_id == "amazon" else [])}
    if table not in tables:                       # table names only from the DB itself (no SQL from the URL)
        raise HTTPException(404, f"{db_id} 에 {table} 표가 없습니다")
    cols = tables[table]["columns"]
    where, params = "", {}
    if q.strip():
        where = " WHERE " + " OR ".join(f'CAST("{c}" AS TEXT) LIKE :q' for c in cols if c not in HIDDEN)
        params["q"] = f"%{q.strip()}%"
    sql = f'SELECT * FROM "{table}"{where} LIMIT {limit} OFFSET {offset}'
    count_sql = f'SELECT COUNT(*) FROM "{table}"{where}'
    if db_id == "service":
        with engine.connect() as conn:
            total = conn.execute(text(count_sql), params).scalar()
            data = [list(r) for r in conn.execute(text(sql), params)]
    else:
        db = _amazon_db()
        if table in ("reviews", "user_reviews"):     # 본문이 DB 에 없어서 상품 ID 로만 찾는다
            if q.strip():
                where, params = " WHERE item = (SELECT item FROM items WHERE item_id = :q)", {"q": q.strip()}
            sql = f'SELECT * FROM "{table}"{where} LIMIT {limit} OFFSET {offset}'
            count_sql = f'SELECT COUNT(*) FROM "{table}"{where}'
        total = db.execute(count_sql, params).fetchone()[0]
        data = [list(r) for r in db.execute(sql, params)]
        db.close()
        if table in ("reviews", "user_reviews"):    # 원본 파일에서 읽은 상품 ID·사용자·본문을 붙여 보인다
            si, oi = cols.index("src"), cols.index("off")
            lines = reviews.lines_for([(r[si], r[oi]) for r in data])
            cols = [*cols, "item_id (원본)", "user_id (원본)", "review (원본)"]
            data = [[*r, (ln or {}).get("item_id"), (ln or {}).get("user_id"), (ln or {}).get("review")]
                    for r, ln in zip(data, lines)]
    hide = [i for i, c in enumerate(cols) if c in HIDDEN]
    for r in data:
        for i in hide:
            r[i] = "(가림)" if r[i] else r[i]
        for i, v in enumerate(r):
            if isinstance(v, (bytes, bytearray)):
                r[i] = f"<{len(v)} bytes>"
            elif v is not None and not isinstance(v, (int, float, str, bool)):
                r[i] = str(v)
    return {"db": db_id, "table": table, "columns": cols, "rows": data, "total": total, "limit": limit,
            "offset": offset}
