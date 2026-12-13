"""규칙 도우미: 고민 → 건강 목표 → 성분 → 상품 (낱말 표로 알아듣고, 정해진 문장으로 답한다).

AI 영양 도우미는 사이트의 Claude(chat_claude.py)다. 이 규칙 도우미는 Claude 를 쓸 수 없을 때(ANTHROPIC_API_KEY 가
없거나 Claude API 가 고장) 대신 답한다. Tools (agent_tools.py): 리뷰 요약, 하루 섭취량 점검, 비교표, 담아 주기
(영양제함·장바구니·관심). 상품은 추천기(service.py: SPiKE recommend, 닿지 않으면 사이트의 인기 순 + 규칙)에서 온다.
"""

import re

from .rules import josa, with_
from .schemas import Profile
from .service import Recommender

# 고민 키워드 -> goal ids (health_goals.csv). 띄어쓰기를 빼고도 찾는다 ("잠이안와").
KEYWORDS = {
    "eye": ["눈", "시력", "침침", "건조한 눈", "안구", "뻑뻑", "눈이 피로", "눈피로", "블루라이트", "모니터"],
    "sleep": ["잠", "수면", "불면", "숙면", "자주 깨", "뒤척", "새벽에 깨", "잠들기", "잠이 안", "꿀잠"],
    "energy": ["피로", "피곤", "기운", "활력", "에너지", "지쳐", "지친", "무기력", "기력", "나른", "축 처", "체력",
               "번아웃", "몸이 무거"],
    "bone": ["뼈", "골다공", "골밀도", "골절"],
    "joint": ["관절", "무릎", "연골", "허리", "뻣뻣", "손목", "어깨 통증"],
    "digestive": ["장", "변비", "소화", "더부룩", "배변", "가스", "설사", "속이 안 좋", "속이 불편", "배가 아프",
                  "장 트러블", "유산균"],
    "immune": ["면역", "감기", "환절기", "잔병", "몸살", "자주 아프"],
    "skin_hair": ["피부", "머리카락", "탈모", "손톱", "모발", "머릿결", "여드름", "주름", "기미", "트러블", "손발톱",
                  "부러져", "갈라져", "푸석"],
    "stress_mood": ["스트레스", "우울", "불안", "기분", "긴장", "예민", "짜증", "멘탈", "마음이"],
    "heart_circulation": ["혈압", "혈행", "콜레스테롤", "중성지방", "심장", "혈액순환", "손발이 차", "수족냉증"],
    "blood_sugar": ["혈당", "당뇨", "단 거"],
    "liver": ["간", "음주", "술", "숙취", "회식"],
    "brain": ["기억", "집중", "인지", "깜빡", "머리가 멍", "공부", "수험"],
    "muscle": ["근육", "운동", "헬스", "쥐가", "근손실", "단백질", "근력"],
    "weight": ["다이어트", "체중", "체지방", "살", "뱃살", "식욕"],
    "blood": ["빈혈", "어지러", "철분", "현기증"],
    "womens": ["임신 준비", "생리", "여성", "갱년기", "질 건강", "PMS"],
    "mens": ["전립선", "남성", "정력"],
    "urinary": ["소변", "방광", "요로", "빈뇨"],
    "respiratory": ["기침", "목이 칼칼", "호흡기", "미세먼지", "가래", "기관지"],
    "oral": ["잇몸", "구강", "입냄새", "치아"],
    "hydration": ["갈증", "탈수", "전해질", "땀을 많이"],
    "antioxidant": ["노화", "항산화", "안티에이징"],
    "thyroid": ["갑상선"],
}
# 고민이 특정 성분을 가리키는 경우 (DATA_CARD 4장 예: 눈 떨림 → 마그네슘)
INGREDIENT_HINTS = {"눈 떨림": "magnesium", "눈꺼풀 떨림": "magnesium", "떨림": "magnesium", "쥐가": "magnesium",
                    "손톱이 잘 부러": "biotin", "손톱이 부러": "biotin", "햇빛": "vitamin_d", "실내에만": "vitamin_d"}
SEE_DOCTOR = ["통증", "피가", "출혈", "열이", "숨", "흉통", "몇 주", "몇 달", "계속", "심해"]
# 쓰지 않는 말: 뜻이 겹쳐 엉뚱한 목표가 잡히는 경우 ("장바구니"의 '장', "간식"의 '간', "살게"의 '살')
NOT_GOAL = ["장바구니", "간식", "간단", "살게", "사줘", "살까", "시간", "주간", "기간", "공간", "인간", "중간", "순간"]


def understand(message: str) -> tuple[list[str], list[str]]:
    """메시지 -> (건강 목표들, 성분 힌트들). 목표는 메시지에 먼저 나온 순서, 최대 3개."""
    ings, rest = [], message
    for phrase, ing in sorted(INGREDIENT_HINTS.items(), key=lambda x: -len(x[0])):   # 긴 말부터: "눈 떨림" 은 "눈" 이 아니다
        if phrase in rest or phrase.replace(" ", "") in rest.replace(" ", ""):
            ings.append(ing)
            rest = rest.replace(phrase, " ")
    for w in NOT_GOAL:
        rest = rest.replace(w, " ")
    flat = rest.replace(" ", "")
    hits = []
    for g, words in KEYWORDS.items():
        pos = [p for w in words for p in (rest.find(w), flat.find(w.replace(" ", ""))) if p >= 0]
        if pos:
            hits.append((min(pos), g))
    return [g for _, g in sorted(hits)][:3], list(dict.fromkeys(ings))


def compose(message: str, goals: list[str], ings: list[str], recs, rec: Recommender, profile: Profile) -> str:
    ref = rec.ref
    if not goals and not ings:
        return ("어떤 점이 신경 쓰이시는지 조금 더 알려 주세요. 예를 들어 ‘눈이 건조해’, ‘잠을 자주 깨’처럼 "
                "말씀해 주시면 맞는 성분과 상품을 찾아 드릴게요.")
    names = [ref.goals.get(g, g) for g in goals]
    parts = []
    if names:
        parts.append(f"{josa(', '.join(names), '과', '와')} 관련된 성분 위주로 골랐어요.")
    if ings:
        parts.append(f"말씀하신 증상에는 {josa(', '.join(ref.ko(i, i) for i in ings), '을', '를')} 많이 찾으세요.")
    if profile.taking:
        parts.append("지금 드시는 영양제와 주성분이 겹치는 상품은 뺐어요.")
    if recs:
        parts.append(f"첫 번째 추천은 {josa('‘' + recs[0].item.name + '’', '이에요', '예요')}.")
    else:
        parts.append("조건에 맞는 상품을 찾지 못했어요. 다른 표현으로 다시 말씀해 주세요.")
    if any(w in message for w in SEE_DOCTOR):
        parts.append("증상이 오래가거나 심해지면 영양제보다 먼저 병원 진료를 받아 보세요.")
    parts.append("영양제는 질병을 진단하거나 치료하지 않아요. 복용 중인 약이 있으면 약사와 먼저 확인해 주세요.")
    return " ".join(parts)


# ---------- 대화 이어 가기: '아까 그거', '두 번째 거', 'A랑 B 차이' ----------
COMPARE = ["차이", "비교", "다른 점", "뭐가 달라", "뭐가 나아", "어떤 게 나아", "어느 게", "어떤게 나아", "뭐가 더", " vs "]
MORE = ["더 보여", "다른 거", "다른거", "또 있", "더 추천", "더 없", "다른 제품"]
ORDINALS = [(("첫 번째", "첫번째", "1번", "첫째", "첫 번"), 0), (("두 번째", "두번째", "2번", "둘째"), 1),
            (("세 번째", "세번째", "3번", "셋째"), 2), (("네 번째", "네번째", "4번"), 3), (("마지막",), -1)]
GENERIC = {"vitamin", "tablets", "capsules", "softgels", "drops", "complex", "plus", "with", "veg", "extra",
           "strength", "formula", "daily", "chewable", "gummies", "powder", "liquid", "count"}
THAT = ["그거", "그 제품", "그 상품", "이거", "이 제품", "아까 거", "아까꺼", "방금 거"]
# '방금 본 상품': 지금 보는 상품 바로 전에 본 상품 (웹이 보내는 recent, 대화 없이 상세만 넘겨 봐도 안다)
PREV = ["방금 전", "방금 본", "방금 거", "방금꺼", "아까 본", "아까 거", "아까꺼", "이전 상품", "이전에 본", "전에 본",
        "앞에 본", "직전", "전 상품", "먼저 본"]
NOW = ["지금 상품", "지금 보는", "이 상품", "이 제품", "이거", "현재 상품"]


def _shown(history) -> list[str]:
    """도우미가 보여 준 상품, 최근 것부터 (중복 없이)."""
    out = []
    for t in reversed(history or []):
        if t.role == "bot":
            out += [i for i in t.items if i not in out]
    return out


def _last_items(history) -> list[str]:
    for t in reversed(history or []):
        if t.role == "bot" and t.items:
            return t.items
    return []


def _last_goals(history) -> list[str]:
    for t in reversed(history or []):
        if t.role == "bot" and t.goals:
            return t.goals
    return []


def _prev(viewing: str | None, recent) -> str | None:
    """지금 보는 상품을 뺀 가장 최근에 본 상품."""
    return next((i for i in (recent or []) if i != viewing), None)


def refs(rec: Recommender, message: str, history, viewing: str | None, recent=None) -> list[str]:
    """메시지가 가리키는 상품들, 말한 순서대로. recent = 최근 본 상품(최신 순)."""
    b, found = rec.b, []
    last = _last_items(history)
    prev = _prev(viewing, recent)
    if prev:                                                   # '방금 전 상품', '아까 본 거'
        pos = min((message.find(w) for w in PREV if w in message), default=-1)
        if pos >= 0:
            found.append((pos, prev))
    if viewing:                                                # '지금 상품', '이거'
        pos = min((message.find(w) for w in NOW if w in message), default=-1)
        if pos >= 0:
            found.append((pos, viewing))
    for words, k in ORDINALS:                                  # '첫 번째랑 세 번째'
        for w in words:
            pos = message.find(w)
            if pos >= 0 and last and -len(last) <= k < len(last):
                found.append((pos, last[k]))
                break
    low = message.lower()
    for iid in _shown(history) + ([viewing] if viewing else []) + list(recent or [])[:10]:   # 이름·브랜드·주성분으로 ('마그네슘 거', 'Greenleaf')
        it = b.by_id.get(iid)
        if not it:
            continue
        keys = [it.name.lower(), (it.one("made_by_brand") or "").lower()]
        main = rec.rules.main(iid)
        if main:
            keys += [rec.ref.ko(main, main).lower(), (it.one("has_main_ingredient") or "").lower()]
        hits = [low.find(k) for k in keys if k and len(k) >= 2 and k in low]
        for tok in re.findall(r"[a-z]+\d+|[a-z]{4,}", it.name.lower()):   # 'K2', 'glycinate' 같은 이름 조각
            if tok not in GENERIC and re.search(rf"(?<![a-z0-9]){re.escape(tok)}(?![a-z0-9])", low):
                hits.append(low.find(tok))
        if hits:
            found.append((min(hits), iid))
    if not found and any(w in message for w in THAT):
        pick = viewing or (last[0] if last else None)
        if pick:
            found.append((0, pick))
    out = []
    for _, iid in sorted(found):
        if iid not in out:
            out.append(iid)
    return out


def _rec(rec: Recommender, iid: str, profile: Profile):
    from .schemas import Rec
    return Rec(item=rec.item_out(rec.b.by_id[iid]), score=0.0, notes=rec.item_notes(iid, profile))


def short_name(rec: Recommender, iid: str) -> str:
    """대화에서 부를 짧은 이름: '브랜드 주성분' (예: Nutricost 타우린). 없으면 상품명 앞부분."""
    it = rec.b.by_id[iid]
    main = rec.rules.main(iid)
    brand = it.one("made_by_brand") or ""
    if brand and main:
        return f"{brand} {rec.ref.ko(main, main)}"
    return it.name if len(it.name) <= 24 else it.name[:23] + "…"


def compare(rec: Recommender, a: str, b: str, profile: Profile, labels: tuple[str, str] = ("", "")) -> dict:
    """두 상품 비교. labels: 앞에 붙일 말 ('방금 본', '지금 보는')."""
    ref, rules = rec.ref, rec.rules
    A, B = _rec(rec, a, profile), _rec(rec, b, profile)
    ma, mb = rules.main(a), rules.main(b)
    sa, sb = short_name(rec, a), short_name(rec, b)
    if sa == sb:                                   # 브랜드·주성분이 같으면 짧은 이름으로 구분이 안 된다
        sa, sb = A.item.name, B.item.name
    na, nb = f"‘{sa}’", f"‘{sb}’"
    la, lb = (f"{labels[0]} " if labels[0] else ""), (f"{labels[1]} " if labels[1] else "")
    parts = [f"{with_(la + na)} {josa(lb + nb, '을', '를')} 비교해 드릴게요."]
    if ma and ma == mb:
        parts.append(f"둘 다 주성분이 {josa(ref.ko(ma, ma), '이라', '라')} 목적이 같아요. 함께 드실 필요는 없고 하나만 고르시면 돼요.")
        only_a = sorted(set(A.item.ingredients) - set(B.item.ingredients))
        only_b = sorted(set(B.item.ingredients) - set(A.item.ingredients))
        if only_a or only_b:
            bits = [f"{na}에는 {josa(', '.join(x[:3]), '이', '가')}" for na, x in ((na, only_a), (nb, only_b)) if x]
            parts.append(", ".join(bits) + " 더 들어 있어요.")
    else:
        ga = [ref.goals.get(g, g) for g, s in ref.goal_ingredients.items() if ma in s][:2]
        gb = [ref.goals.get(g, g) for g, s in ref.goal_ingredients.items() if mb in s][:2]
        parts.append(f"주성분이 달라요. {josa(na, '은', '는')} {ref.ko(ma, ma) if ma else '여러 성분'}"
                     + (f"({', '.join(ga)})" if ga else "") + f", {josa(nb, '은', '는')} {ref.ko(mb, mb) if mb else '여러 성분'}"
                     + (f"({', '.join(gb)})" if gb else "") + " 쪽이에요.")
        if ma and mb and mb in rules.complements_of({ma}):
            parts.append("두 성분은 함께 먹으면 좋은 조합이라, 둘 다 드셔도 괜찮아요.")
    fa, fb = A.item.form, B.item.form
    if fa and fb and fa != fb:
        parts.append(f"제형은 {josa(na, '이', '가')} {FORMS.get(fa, fa)}, {josa(nb, '이', '가')} {josa(FORMS.get(fb, fb), '이에요', '예요')}.")
    if A.item.brand and B.item.brand and A.item.brand != B.item.brand:
        parts.append(f"브랜드는 {with_(A.item.brand)} {josa(B.item.brand, '이에요', '예요')}.")
    warn = lambda r: [n.text for n in r.notes if n.level == "warn"]
    good = lambda r: [n.text for n in r.notes if n.level == "good"]
    wa, wb = warn(A), warn(B)
    if wa:
        parts.append(f"{josa(na, '은', '는')} 주의할 점이 있어요: {wa[0]}")
    if wb:
        parts.append(f"{josa(nb, '은', '는')} 주의할 점이 있어요: {wb[0]}")
    score = lambda r: len(good(r)) - 2 * len(warn(r))
    if score(A) != score(B):
        win, why = (A, good(A) or ["주의할 점이 없어요."]) if score(A) > score(B) else (B, good(B) or ["주의할 점이 없어요."])
        parts.append(f"지금 드시는 영양제와 등록하신 정보로 보면 {josa(na if win is A else nb, '이', '가')} 더 잘 맞아요. {why[0]}")
    else:
        parts.append("지금 정보로는 둘 다 비슷하게 맞아요. 먹기 편한 제형으로 고르셔도 돼요.")
    return {"reply": " ".join(parts), "goals": [], "items": [A, B]}


FORMS = {"softgel": "소프트젤", "tablet": "정제", "capsule": "캡슐", "liquid": "액상", "powder": "분말",
         "gummy": "구미", "chewable": "씹어 먹는 정제", "lozenge": "녹여 먹는 정제"}


def about(rec: Recommender, iid: str, profile: Profile) -> dict:
    """한 상품에 대한 질문 ('그거 같이 먹어도 돼?')."""
    item = rec.b.by_id[iid]
    notes = rec.item_notes(iid, profile)
    recs, _ = rec.pairs(iid, profile, limit=4)
    reply = f"‘{item.name}’ 기준으로 말씀드릴게요. " + " ".join(n.text for n in notes)
    caut = rec.cautions_text(iid)
    if caut:
        reply += f" 식약처 섭취 주의사항: {caut[0]}"
    if recs:
        reply += f" 함께 드시기 좋은 것으로 {josa('‘' + recs[0].item.name + '’', '을', '를')} 추천해요."
    return {"reply": reply, "goals": [], "items": recs}


REVIEW = ["후기", "리뷰", "평가", "평점", "별점", "반응", "먹어본 사람", "먹어 본 사람", "사람들은", "평이"]
DOSE = ["같이 먹어도", "함께 먹어도", "다 먹어도", "같이 먹으면", "함께 먹으면", "섭취량", "과다", "너무 많", "상한",
        "하루 합계", "한꺼번에", "겹쳐", "과하", "괜찮을까", "먹어도 돼", "먹어도 될"]
ALL = ["전부", "모두", "다 담", "다 넣", "다 추가", "셋 다", "둘 다", "네 개 다", "세 개 다"]


def chat(rec: Recommender, profile: Profile, message: str, viewing: str | None = None, history=None,
         user=None, db=None, recent=None) -> dict:
    from . import agent_tools as T
    from .engine import doses
    history = history or []
    goals, ings = understand(message)
    recent = [i for i in (recent or []) if i in rec.b.by_id]
    pointed = refs(rec, message, history, viewing, recent)

    # 4. 담아 주기: "1번 영양제함에 추가해", "전부 장바구니에 담아줘"
    target = T.action_target(message)
    if target:
        picks = list(_last_items(history)) if any(w in message for w in ALL) else pointed
        if not picks and viewing:
            picks = [viewing]
        label = T.TARGETS[target][1]
        if not picks:
            return {"reply": f"어떤 상품을 {label}에 넣을까요? '1번', '첫 번째'처럼 말씀해 주세요.", "goals": [], "items": []}
        if user is None or db is None:
            return {"reply": f"{label}에 넣으려면 로그인해 주세요.", "goals": [], "items": [_rec(rec, i, profile) for i in picks]}
        done = T.apply_action(db, user, target, picks)
        names = [rec.b.by_id[i].name for i in done]
        reply = f"{josa('‘' + names[0] + '’', '을', '를')}" + (f" 포함해 {len(names)}개를" if len(names) > 1 else "") \
            + f" {label}에 넣었어요."
        if target == "cabinet":
            reply += " 이제 추천에서 이 상품과 주성분이 겹치는 상품은 빠져요."
        return {"reply": reply, "goals": [], "items": [_rec(rec, i, profile) for i in done],
                "actions": [{"target": target, "items": done}]}

    # 3. 비교: 표와 함께
    if any(w in message for w in COMPARE):
        prev = _prev(viewing, recent)
        said_prev = any(w in message for w in PREV)
        pair = pointed[:2]
        # 상세 화면에서는 '지금 보는 상품'이 비교 대상 하나다 (이전 대화에서 보여 준 상품보다 먼저)
        if viewing and len(pair) < 2 and viewing not in pair:
            pair = pair + [viewing]
        if len(pair) < 2 and prev and prev not in pair and (said_prev or viewing):   # A → B 상세로 와서 "뭐가 달라?"
            pair = [prev] + pair
        if len(pair) < 2:                                          # 대화에서 보여 준 상품
            pair = (pair + [i for i in _last_items(history) if i not in pair])[:2]
        if len(pair) < 2 and not viewing and len(recent) >= 2:     # 상세 화면 밖: 최근 본 두 상품
            pair = (pair + [i for i in recent if i not in pair])[:2]
        if len(pair) == 2:
            if viewing in pair and prev in pair:                   # 방금 본 → 지금 보는 순서로
                pair = [prev, viewing]
            labels = tuple("지금 보는" if i == viewing else "방금 본" if i == prev and said_prev else "" for i in pair)
            out = compare(rec, pair[0], pair[1], profile, labels)
            out["table"] = T.compare_table(rec, doses, pair[0], pair[1],
                                           {r.item.id: r.notes for r in out["items"]})
            return out
        return {"reply": "어떤 두 상품을 비교할까요? 상품 이름이나 '첫 번째랑 두 번째'처럼 말씀해 주세요.", "goals": [], "items": []}
    if any(w in message for w in MORE) and not goals and not ings:
        prev = _last_goals(history)
        if prev:
            shown = set(_shown(history))
            recs, _ = rec.recommend(profile, goals=prev, limit=12)
            recs = [r for r in recs if r.item.id not in shown][:4]
            if recs:
                return {"reply": f"앞에서 보여 드린 것 말고 {josa('‘' + recs[0].item.name + '’', '도', '도')} 있어요. "
                                 "드시는 영양제와 겹치는 건 뺐어요.", "goals": prev, "items": recs}
            return {"reply": "조건에 맞는 다른 상품은 지금은 없어요. 다른 고민을 말씀해 주시면 다시 찾아 드릴게요.",
                    "goals": prev, "items": []}
    # 1. 리뷰 요약: "이거 먹은 사람들 후기 어때?"
    if any(w in message for w in REVIEW):
        pick = pointed[0] if pointed else (viewing or (_last_items(history)[:1] or [None])[0])
        if pick:
            s = T.review_summary(rec, pick)
            return {"reply": s["text"], "goals": [], "items": [_rec(rec, pick, profile)], "table": s["table"]}
        return {"reply": "어떤 상품의 리뷰를 볼까요? 상품 화면에서 묻거나 '1번 후기 어때?'처럼 말씀해 주세요.",
                "goals": [], "items": []}

    # 2. 하루 섭취량: "이거 다 같이 먹어도 돼?" — 영양제함 + 장바구니 + 말한(보고 있는) 상품
    if any(w in message for w in DOSE) and not goals:
        basket = list(profile.taking) + ([c.item_id for c in user.cart] if user is not None else []) \
            + (pointed or ([viewing] if viewing else []))
        if basket:
            d = T.dose_check(rec, doses, basket)
            extra = [i for i in (pointed or ([viewing] if viewing else [])) if i in rec.b.by_id]
            if extra:                           # 한 상품에 대한 질문: 겹침·주의 설명 + (함량을 알면) 하루 합계
                out = about(rec, extra[0], profile)
                if d.get("table"):
                    out["reply"] += " " + d["text"]
                    out["table"] = d["table"]
                return out
            return {"reply": d["text"], "goals": [], "items": [], "table": d["table"]}

    if pointed and not goals and not ings:
        return about(rec, pointed[0], profile)
    if viewing and not goals and not ings:
        return about(rec, viewing, profile)
    said = list(goals)
    for i in ings:                                   # ingredient hint → the goals that list it
        goals += [g for g, s in rec.ref.goal_ingredients.items() if i in s and g not in goals][:1]
    recs, _ = rec.recommend(profile, goals=goals, limit=4) if goals else ([], "")
    if ings:
        recs.sort(key=lambda r: 0 if r.item.main and r.item.main.id in ings else 1)
    return {"reply": compose(message, said, ings, recs, rec, profile), "goals": goals, "items": recs}
