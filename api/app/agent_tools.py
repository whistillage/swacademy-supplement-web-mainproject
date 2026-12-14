"""AI 도우미의 도구 (LLM 없이, 데이터와 규칙으로).

  review_summary   리뷰 요약: 최근 아마존 리뷰를 맛·냄새·삼키기·효과·부작용·가격·포장 별로 세고, 별점 높은/낮은 리뷰에서
                   대표 문장을 고른다. 낮은 별점에서 가장 많이 나온 불만을 알려 준다.
  dose_check       하루 섭취량 점검: 영양제함·장바구니(·보고 있는 상품)의 DSLD 라벨 함량을 성분별로 더해 식약처 건강기능
                   식품 1일 섭취량 상한과 비교한다. 라벨 함량이 있는 상품만 계산된다 (약 4천 개).
  compare_table    두 상품 비교표: 브랜드·주성분·제형·가격·평점·주요 함량·리뷰 장단점·드시는 영양제와의 관계.
  apply_action     담아 주기: 영양제함·장바구니·관심에 넣는다 (로그인한 회원).

리뷰 원문은 영어라 대표 문장은 원문 그대로 보여 준다 (번역하려면 LLM 이 필요).
"""

import csv
import re
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy.orm import Session

from .models import CabinetItem, CartItem, User, WishlistItem
from .service import Recommender

# ---------- 리뷰 요약 ----------
ASPECTS = {   # 이름: (영어 단어들)
    "효과": ["works", "worked", "working", "effective", "difference", "noticed", "notice", "helps", "helped",
            "results", "improve", "improved", "improvement", "better"],
    "부작용": ["side effect", "nausea", "nauseous", "stomach", "upset", "headache", "diarrhea", "constipat",
             "cramp", "rash", "jittery", "insomnia", "bloat", "reflux", "heartburn", "dizzy", "allerg"],
    "맛": ["taste", "tastes", "flavor", "flavour", "delicious", "yummy", "aftertaste", "bitter", "chalky",
          "sweet", "sour"],
    "냄새": ["smell", "smells", "odor", "odour", "fishy", "burp"],
    "삼키기·크기": ["swallow", "large pill", "huge", "big pill", "pill size", "size of", "too big", "small pill",
                "choke", "chew"],
    "가격": ["price", "value", "worth", "expensive", "cheap", "affordable", "cost"],
    "포장·배송": ["packag", "bottle", "seal", "broken", "melted", "expired", "arrived", "damaged", "leak"],
}
_PATTERNS = {a: re.compile(r"\b(" + "|".join(re.escape(w) for w in ws) + r")", re.I) for a, ws in ASPECTS.items()}
_SENT = re.compile(r"(?<=[.!?])\s+")


def _sentence(text: str, pat: re.Pattern) -> str | None:
    best = None
    for s in _SENT.split(text.replace("\n", " ")):
        s = s.strip()
        if 25 <= len(s) <= 160 and pat.search(s) and (best is None or len(s) < len(best)):
            best = s
    return best


@dataclass
class AspectStat:
    name: str
    mentions: int = 0
    pos: int = 0
    neg: int = 0
    good: str | None = None
    bad: str | None = None


def review_summary(rec: Recommender, item_id: str, sample: int = 400) -> dict:
    """최근 sample 개 리뷰로 요약. {count, avg, read, aspects[...], complaint, text, table}."""
    revs = rec.reviews.page(item_id, sample, 0)
    st = rec.reviews.of(item_id)
    name = rec.b.by_id[item_id].name
    if not revs:
        return {"text": f"‘{name}’에는 아직 볼 수 있는 리뷰가 없어요.", "table": None}
    stats = {a: AspectStat(a) for a in ASPECTS}
    low_counts: dict[str, int] = defaultdict(int)
    for r in revs:
        text = f"{r.title}. {r.text}"
        for a, pat in _PATTERNS.items():
            if not pat.search(text):
                continue
            s = stats[a]
            s.mentions += 1
            if r.rating >= 4:
                s.pos += 1
                s.good = s.good or _sentence(text, pat)
            elif r.rating <= 2:
                s.neg += 1
                s.bad = s.bad or _sentence(text, pat)
                low_counts[a] += 1
    shown = sorted((s for s in stats.values() if s.mentions >= max(3, len(revs) // 50)),
                   key=lambda s: -s.mentions)[:5]
    low = sum(1 for r in revs if r.rating <= 2)
    complaint = max(low_counts, key=low_counts.get) if low_counts else None
    pct = lambda a, b: round(100 * a / b) if b else 0
    parts = [f"‘{name}’ 리뷰 {st.count:,}개, 평균 ★{st.avg}. 최근 {len(revs):,}개를 읽어 봤어요."]
    if shown:
        parts.append("많이 이야기한 것은 " + ", ".join(
            f"{s.name}({s.mentions}개 중 좋게 {pct(s.pos, s.mentions)}%)" for s in shown[:3]) + "예요.")
    if complaint and low >= 3:
        parts.append(f"별점 1~2점 리뷰 {low}개에서는 ‘{complaint}’ 불만이 가장 많았어요 ({low_counts[complaint]}개).")
    elif low < 3:
        parts.append("낮은 별점 리뷰는 거의 없어요.")
    parts.append("대표 리뷰는 아래 표에 원문으로 붙였어요.")
    table = {"columns": ["주제", "언급", "좋게 말함", "좋은 리뷰에서", "아쉬운 리뷰에서"],
             "rows": [[s.name, f"{s.mentions}개", f"{pct(s.pos, s.mentions)}%", s.good or "–", s.bad or "–"]
                      for s in shown]}
    return {"text": " ".join(parts), "table": table if shown else None,
            "aspects": {s.name: s for s in shown}, "complaint": complaint}


# ---------- 하루 섭취량 ----------
IU_TO_MG = {"vitamin_d": 0.000025, "vitamin_a": 0.0003, "vitamin_e": 0.67}


def to_mg(amount: float, unit: str, ingredient: str) -> float | None:
    u = (unit or "").strip().lower().replace("μ", "u").replace("µ", "u")
    if u.startswith("mcg") or u.startswith("ug"):
        return amount / 1000
    if u.startswith("mg"):
        return amount
    if u in ("g", "g/일", "gram(s)", "grams", "gram"):
        return amount * 1000
    if u == "iu" and ingredient in IU_TO_MG:
        return amount * IU_TO_MG[ingredient]
    return None


class Doses:
    """DSLD 라벨 함량 (reference/item_doses.csv) 과 식약처 1일 섭취량 상한 (mfds_cautions.csv daily_max)."""

    def __init__(self, folder: Path):
        self.items: dict[str, dict[str, float]] = defaultdict(dict)     # item -> ingredient -> mg/일
        self.limits: dict[str, float] = {}                             # ingredient -> mg/일 (가장 낮은 상한)
        p = folder / "item_doses.csv"
        if p.exists():
            with open(p, encoding="utf-8", newline="") as f:
                for r in csv.DictReader(f):
                    ing = r.get("ingredient_id")
                    try:
                        amt = float(r.get("daily_amount") or r.get("amount") or "")
                    except ValueError:
                        continue
                    mg = to_mg(amt, r.get("unit", ""), ing or "")
                    if ing and mg is not None:
                        self.items[r["item_id"]][ing] = self.items[r["item_id"]].get(ing, 0) + mg
        p = folder / "mfds_cautions.csv"
        if p.exists():
            with open(p, encoding="utf-8", newline="") as f:
                for r in csv.DictReader(f):
                    ing = r.get("ingredient_id")
                    try:
                        mx = float(r.get("daily_max") or "")
                    except ValueError:
                        continue
                    mg = to_mg(mx, r.get("unit", ""), ing or "")
                    if ing and mg and (ing not in self.limits or mg < self.limits[ing]):
                        self.limits[ing] = mg


def _fmt_mg(mg: float) -> str:
    if mg >= 1000:
        return f"{mg / 1000:.1f} g"
    if mg >= 1:
        return f"{mg:.0f} mg" if mg >= 10 else f"{mg:.1f} mg"
    return f"{mg * 1000:.0f} µg"


def dose_check(rec: Recommender, doses: Doses, item_ids: list[str]) -> dict:
    b, ref = rec.b, rec.ref
    item_ids = [i for i in dict.fromkeys(item_ids) if i in b.by_id]
    if not item_ids:
        return {"text": "점검할 영양제가 없어요. 영양제함이나 장바구니에 넣은 뒤 다시 물어봐 주세요.", "table": None}
    known = [i for i in item_ids if i in doses.items]
    unknown = [b.by_id[i].name for i in item_ids if i not in doses.items]
    total: dict[str, float] = defaultdict(float)
    who: dict[str, list[str]] = defaultdict(list)
    for i in known:
        for ing, mg in doses.items[i].items():
            total[ing] += mg
            who[ing].append(b.by_id[i].name)
    rows, over, near = [], [], []
    for ing, mg in sorted(total.items(), key=lambda x: -(x[1] / doses.limits[x[0]] if x[0] in doses.limits else 0)):
        lim = doses.limits.get(ing)
        ratio = mg / lim if lim else None
        if ratio is not None and ratio >= 1:
            over.append(ref.ko(ing, ing))
        elif ratio is not None and ratio >= 0.8:
            near.append(ref.ko(ing, ing))
        if lim or len(who[ing]) > 1:
            rows.append([ref.ko(ing, ing), _fmt_mg(mg), _fmt_mg(lim) if lim else "–",
                         f"{round(ratio * 100)}%" if ratio is not None else "–", ", ".join(n[:28] for n in who[ing])])
    if not known:
        return {"text": f"영양제 {len(item_ids)}개 모두 라벨 함량 정보(DSLD)가 없어서 하루 섭취량을 계산하지 못했어요. "
                        "주성분이 겹치는지는 상품마다 따로 알려 드릴 수 있어요. 약을 드시면 약사와 확인해 주세요.",
                "table": None, "over": [], "near": []}
    parts = [f"영양제 {len(item_ids)}개 중 라벨 함량이 있는 {len(known)}개로 하루 섭취량을 더해 봤어요."]
    if over:
        parts.append(f"{', '.join(over)}은(는) 식약처 건강기능식품 1일 섭취량 상한을 넘어요. 하나를 빼거나 격일로 드시는 걸 고려해 보세요.")
    if near:
        parts.append(f"{', '.join(near)}은(는) 상한에 가까워요 (80% 이상).")
    if not over and not near and known:
        parts.append("상한에 가까운 성분은 없어요.")
    if unknown:
        parts.append(f"함량 정보가 없어 빠진 상품: {', '.join(n[:30] for n in unknown[:3])}"
                     + (f" 외 {len(unknown) - 3}개" if len(unknown) > 3 else "") + ".")
    parts.append("상한은 식약처 건강기능식품 원료 기준이고, 식사로 먹는 양은 포함하지 않았어요. 약을 드시면 약사와 확인해 주세요.")
    table = {"columns": ["성분", "하루 합계", "1일 상한", "비율", "들어 있는 상품"], "rows": rows[:10]} if rows else None
    return {"text": " ".join(parts), "table": table, "over": over, "near": near}


# ---------- 비교표 ----------
FORMS_KO = {"softgel": "소프트젤", "tablet": "정제", "capsule": "캡슐", "liquid": "액상", "powder": "분말",
            "gummy": "구미", "chewable": "씹어 먹는 정제", "lozenge": "녹여 먹는 정제"}


def compare_table(rec: Recommender, doses: Doses, a: str, b: str, notes: dict[str, list]) -> dict:
    ref = rec.ref
    A, B = rec.item_out(rec.b.by_id[a]), rec.item_out(rec.b.by_id[b])
    sa, sb = review_summary(rec, a, 300), review_summary(rec, b, 300)

    def price(x):
        return "–" if x.price_usd is None else (f"약 ${x.price_usd:.2f}" if x.price_estimated else f"${x.price_usd:.2f}")

    def rating(x):
        return f"★{x.rating_avg} ({x.review_count:,})" if x.review_count else "–"

    def top_doses(iid):
        d = doses.items.get(iid, {})
        return ", ".join(f"{ref.ko(i, i)} {_fmt_mg(mg)}" for i, mg in sorted(d.items(), key=lambda x: -x[1])[:3]) or "라벨 정보 없음"

    def praise(s):
        asp = s.get("aspects") or {}
        best = max(asp.values(), key=lambda v: (v.pos, v.mentions), default=None)
        return f"{best.name} ({best.pos}개)" if best and best.pos else "–"

    def complaint(s):
        asp = s.get("aspects") or {}
        c = s.get("complaint")
        return f"{c} ({asp[c].neg}개)" if c and c in asp and asp[c].neg else "–"

    def fit(iid):
        ws = [n.text for n in notes.get(iid, []) if n.level == "warn"]
        gs = [n.text for n in notes.get(iid, []) if n.level == "good"]
        return ws[0] if ws else (gs[0] if gs else "겹치는 성분 없음")

    rows = [
        ["브랜드", A.brand or "–", B.brand or "–"],
        ["주성분", A.main.name if A.main else "–", B.main.name if B.main else "–"],
        ["제형", FORMS_KO.get(A.form or "", A.form or "–"), FORMS_KO.get(B.form or "", B.form or "–")],
        ["가격", price(A), price(B)],
        ["평점 (리뷰 수)", rating(A), rating(B)],
        ["주요 함량 (하루)", top_doses(a), top_doses(b)],
        ["리뷰에서 많이 칭찬", praise(sa), praise(sb)],
        ["리뷰에서 많이 아쉬움", complaint(sa), complaint(sb)],
        ["드시는 영양제와", fit(a), fit(b)],
    ]
    short = lambda n: n if len(n) <= 26 else n[:25] + "…"
    return {"columns": ["", f"1. {short(A.name)}", f"2. {short(B.name)}"], "rows": rows}


# ---------- 담아 주기 ----------
TARGETS = {   # 대상: (말, 이름)
    "cabinet": (["영양제함", "먹는 중", "먹고 있", "복용 중", "드시는"], "영양제함"),
    "cart": (["장바구니", "카트", "구매할", "살게"], "장바구니"),
    "wishlist": (["관심", "찜", "위시", "나중에"], "관심"),
}
ADD_WORDS = ["담아", "넣어", "추가", "찜해", "저장", "등록"]


def action_target(message: str) -> str | None:
    if not any(w in message for w in ADD_WORDS) and "찜" not in message:
        return None
    for t, (words, _) in TARGETS.items():
        if any(w in message for w in words):
            return t
    return "cart" if "담아" in message else None


def apply_action(db: Session, user: User, target: str, item_ids: list[str]) -> list[str]:
    """넣은 상품 ID (이미 있던 것은 장바구니면 수량 +1, 나머지는 그대로)."""
    done = []
    if target == "cabinet":
        have = {c.item_id for c in user.cabinet}
        for i in item_ids:
            if i not in have:
                db.add(CabinetItem(user_id=user.id, item_id=i, source="manual"))
            done.append(i)
    elif target == "wishlist":
        have = {w.item_id for w in user.wishlist}
        for i in item_ids:
            if i not in have:
                db.add(WishlistItem(user_id=user.id, item_id=i))
            done.append(i)
    elif target == "cart":
        cart = {c.item_id: c for c in user.cart}
        for i in item_ids:
            if i in cart:
                cart[i].qty = min(99, cart[i].qty + 1)
            else:
                db.add(CartItem(user_id=user.id, item_id=i, qty=1))
            done.append(i)
    db.commit()
    return done
