"""raw/interactions.jsonl (아마존 리뷰) -> AMAZON_DIR (api/data/amazon): 상품별 리뷰 색인과 데이터셋 사용자 3명.

서버가 켜질 때 (engine.py) reviews.sqlite 가 없거나, 다른 번들(modelVersion)이나 다른 원본 파일로 만든 것이면
AMAZON_RAW 로 다시 만든다. 직접 만들려면: python tools/build_amazon_data.py <interactions.jsonl>

리뷰 본문은 복사하지 않는다. 원본(1.5GB)에서 번들 상품 리뷰가 약 360만 개라 본문까지 넣으면 1GB 를 넘어서,
DB 에는 상품·사용자·별점·시각과 **원본 파일 속 위치(바이트)** 만 두고, 목록을 보여 줄 때 그 줄만 원본에서 읽는다
(app/reviews.py). 그래서 원본 파일을 옮기거나 지우면 본문이 안 보이고, 서버가 다음에 켜질 때 새 위치로 다시 만든다.

interactions.jsonl 한 줄 = {"user_id", "item_id", "review", "timestamp"(초), "rating"}.
원본에 '구매 인증'·'도움이 됨' 값은 없다.

reviews.sqlite (실제 데이터 약 360만 행 → 100MB 안팎)
  reviews(item, ts, src, off, rating)         상품 순서로 저장 (WITHOUT ROWID, 따로 색인 없음). item = 번들 상품 행
                                              번호, ts = 초, src·off = 원본 파일 번호·바이트 위치
  user_reviews(user, item, ts, src, off)      학습 데이터 사용자(user_ids.txt)의 리뷰만, user = user_id 의 해시(정수)
  items(item, item_id)                        번들 상품 행 번호 -> 상품 ID
  item_stats(item_id, n, rating_sum, r1..r5)  상품별 리뷰 수·별점 합·별점별 수
  sources(src, path, size, mtime)             원본 파일 (바뀌었는지 확인용)
demo_users.json  학습 데이터 사용자(user_ids.txt) 중 무작위 3명: 로그인 이메일, 계정마다 무작위 비밀번호, 닉네임
build.json       번들 modelVersion, 원본 파일, 행 수, DB 크기
"""

import hashlib
import json
import random
import secrets
import shutil
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

WEAK_PASSWORDS = {"amazon1234"}    # 예전 버전이 쓰던 값: 브라우저가 '유출된 비밀번호' 경고를 띄워서 바꾼다 (seed.py)


def new_password() -> str:
    """데이터셋 계정 비밀번호: 계정마다 무작위 (알려진 유출 비밀번호 목록에 걸리지 않게)."""
    return "oni-" + secrets.token_urlsafe(12)
TITLE_MAX = 120
BYTES_PER_REVIEW = 40          # DB 크기 어림. 만들기 전에 디스크 여유를 확인한다


class NotEnoughDisk(RuntimeError):
    pass


def user_key(user_id: str) -> int:
    """user_id -> 양의 64비트 정수 (DB 를 작게). 같은 값이 겹칠 확률은 무시할 만하고, 읽을 때 원본 줄로 다시 확인한다."""
    return int.from_bytes(hashlib.blake2b(user_id.encode(), digest_size=7).digest(), "big")


def split_title(review: str) -> tuple[str, str]:
    """수집할 때 제목을 본문 앞 줄에 붙였다 (supplement-kg 03_collect_reviews): 짧은 첫 줄 + 줄바꿈이면 제목."""
    review = (review or "").strip()
    head, sep, rest = review.partition("\n")
    if sep and rest.strip() and len(head) <= TITLE_MAX:
        return head.strip(), rest.strip()
    return "", review


def _file_sig(path: Path) -> dict:
    st = path.stat()
    return {"path": str(path.resolve()), "size": st.st_size, "mtime": st.st_mtime}


def built_for(out: Path, raw: Path | None = None) -> str | None:
    """The bundle modelVersion the folder was built for, if it is built and (when raw is given) from that very file
    unchanged. None: build it (again)."""
    info = out / "build.json"
    if not (out / "reviews.sqlite").exists() or not info.exists():
        return None
    try:
        b = json.loads(info.read_text(encoding="utf-8"))
    except ValueError:
        return None
    if raw is not None:
        try:
            sig = _file_sig(raw)
        except OSError:
            return None
        src = b.get("sources") or []
        # 같은 파일인지는 이름과 크기로 본다 (다른 컴퓨터·Docker 로 옮겨 경로가 바뀌어도 다시 만들지 않게)
        if not any(Path(s.get("path") or "").name == Path(sig["path"]).name and s.get("size") == sig["size"]
                   for s in src):
            return None
    return b.get("modelVersion")


def build(inputs: list[Path], bundle: Path, out: Path, seed: int = 2026, users: int = 3, log=print) -> dict:
    inputs = [Path(p).expanduser() for p in inputs]
    for p in inputs:
        if p.suffix == ".gz":
            raise ValueError(f"압축 파일은 쓸 수 없어요 (본문을 원본에서 바로 읽기 때문): {p}. 풀어서 주세요")
    manifest = json.loads((bundle / "manifest.json").read_text(encoding="utf-8"))
    item_ids = (bundle / "item_ids.txt").read_text(encoding="utf-8").split()
    item_row = {i: n for n, i in enumerate(item_ids)}
    model_users = (bundle / "user_ids.txt").read_text(encoding="utf-8").split()
    purchases = (bundle / "purchases.txt").read_text(encoding="utf-8").splitlines()

    out.mkdir(parents=True, exist_ok=True)
    tmp = out / "reviews.sqlite.tmp"
    tmp.unlink(missing_ok=True)                                   # 지난번에 실패하고 남은 것
    raw_bytes = sum(p.stat().st_size for p in inputs)
    need = raw_bytes // 300 * BYTES_PER_REVIEW + (50 << 20)       # 줄 평균 약 300바이트
    free = shutil.disk_usage(out).free
    if free < need:
        raise NotEnoughDisk(f"디스크 여유 {free / 2**30:.2f} GB, 필요 약 {need / 2**30:.2f} GB")
    log(f"아마존 리뷰 DB 만드는 중: 번들 {bundle} (상품 {len(item_ids):,}, 사용자 {len(model_users):,}), "
        f"원본 {raw_bytes / 2**30:.2f} GB, 디스크 여유 {free / 2**30:.1f} GB")

    db = sqlite3.connect(tmp)
    try:
        db.executescript("""
            PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF; PRAGMA temp_store=MEMORY; PRAGMA cache_size=-262144;
            CREATE TABLE reviews(item INTEGER, ts INTEGER, src INTEGER, off INTEGER, rating INTEGER,
                                 PRIMARY KEY(item, ts, src, off)) WITHOUT ROWID;
            CREATE TABLE user_reviews(user INTEGER, item INTEGER, ts INTEGER, src INTEGER, off INTEGER, rating INTEGER);
            CREATE TABLE items(item INTEGER PRIMARY KEY, item_id TEXT);
            CREATE TABLE sources(src INTEGER PRIMARY KEY, path TEXT, size INTEGER, mtime REAL);
        """)
        db.executemany("INSERT INTO items VALUES(?,?)", enumerate(item_ids))
        c = {"lines": 0, "kept": 0, "other_items": 0, "bad": 0, "model_user_reviews": 0}
        sql = "INSERT OR IGNORE INTO reviews VALUES(?,?,?,?,?)"
        user_sql = "INSERT INTO user_reviews VALUES(?,?,?,?,?,?)"
        model_keys = {user_key(u) for u in model_users}
        batch, user_batch, sources = [], [], []
        for src, path in enumerate(sorted(inputs)):
            sig = _file_sig(path)
            sources.append(sig)
            db.execute("INSERT INTO sources VALUES(?,?,?,?)", (src, sig["path"], sig["size"], sig["mtime"]))
            off = 0
            with open(path, "rb") as f:
                for line in f:
                    here, off = off, off + len(line)
                    c["lines"] += 1
                    try:
                        r = json.loads(line)
                        row = item_row.get(r["item_id"])
                    except (ValueError, KeyError, TypeError):
                        c["bad"] += 1
                        continue
                    if row is None:
                        c["other_items"] += 1
                        continue
                    rating = max(1, min(5, int(round(float(r.get("rating") or 0)))))
                    ts = int(r.get("timestamp") or 0)
                    batch.append((row, ts, src, here, rating))
                    key = user_key(r["user_id"])
                    if key in model_keys:
                        user_batch.append((key, row, ts, src, here, rating))
                        c["model_user_reviews"] += 1
                    c["kept"] += 1
                    if len(batch) >= 100_000:
                        db.executemany(sql, batch)
                        db.executemany(user_sql, user_batch)
                        batch.clear()
                        user_batch.clear()
                    if c["lines"] % 500_000 == 0:
                        log(f"  {c['lines']:,} 줄 읽음, 번들 상품 리뷰 {c['kept']:,}")
        if batch:
            db.executemany(sql, batch)
            db.executemany(user_sql, user_batch)
        log("  상품별 개수·색인 만드는 중")
        db.executescript("""
            CREATE INDEX ix_user_reviews ON user_reviews(user, ts);
            CREATE TABLE item_stats AS
              SELECT i.item_id AS item_id, COUNT(*) AS n, SUM(r.rating) AS rating_sum,
                     SUM(r.rating=1) AS r1, SUM(r.rating=2) AS r2, SUM(r.rating=3) AS r3,
                     SUM(r.rating=4) AS r4, SUM(r.rating=5) AS r5
              FROM reviews r JOIN items i ON i.item = r.item GROUP BY r.item;
            CREATE UNIQUE INDEX ix_item_stats ON item_stats(item_id);
        """)
        covered = db.execute("SELECT COUNT(*) FROM item_stats").fetchone()[0]

        # 학습 데이터 사용자 중 무작위 3명: 번들 상품을 3개 이상 리뷰했고, 리뷰 글이 있는 사람
        rng = random.Random(seed)
        order = list(range(len(model_users)))
        rng.shuffle(order)
        picked = []
        files = [open(p, "rb") for p in sorted(inputs)]
        try:
            for row in order:
                uid = model_users[row]
                if len(purchases[row].split()) < 3:
                    continue
                rows = db.execute("SELECT item, src, off FROM user_reviews WHERE user=?", (user_key(uid),)).fetchall()
                if len({r[0] for r in rows}) < 3:
                    continue
                texts = []
                for _, src, off in rows:
                    files[src].seek(off)
                    texts.append(json.loads(files[src].readline()).get("review") or "")
                if any(len(t) > 20 for t in texts):
                    picked.append(uid)
                if len(picked) == users:
                    break
        finally:
            for f in files:
                f.close()
        db.commit()
        db.execute("VACUUM")
    except BaseException:
        db.close()
        tmp.unlink(missing_ok=True)                               # 실패하면 반쯤 만든 파일을 지운다
        raise
    db.close()
    final = out / "reviews.sqlite"
    final.unlink(missing_ok=True)
    tmp.rename(final)

    demo = [{"model_user_id": uid, "email": f"amazon{n}@example.com", "password": new_password(),
             "nickname": f"아마존{n}_{uid[-4:].upper()}"} for n, uid in enumerate(picked, 1)]
    (out / "demo_users.json").write_text(json.dumps(demo, ensure_ascii=False, indent=2), encoding="utf-8")
    info = {"createdAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "modelVersion": manifest.get("modelVersion"), "bundle": str(bundle), "sources": sources, "seed": seed,
            "counts": c, "items_with_reviews": covered, "items": len(item_ids),
            "sqlite_mb": round(final.stat().st_size / 2**20, 1),
            "demo_users": [d["model_user_id"] for d in demo],
            "note": "리뷰 본문은 원본 파일(sources)에서 읽는다. 원본을 옮기면 서버가 다음에 켜질 때 다시 만든다"}
    (out / "build.json").write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
    log(f"아마존 리뷰 DB 완료: 리뷰 {c['kept']:,}개, 리뷰 있는 상품 {covered:,}/{len(item_ids):,}, "
        f"DB {info['sqlite_mb']} MB, 데이터셋 사용자 {', '.join(d['email'] for d in demo)}")
    return info
