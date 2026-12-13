"""Recommendation lists: SPiKE's recommend (model + post-processing rules), with the site's notes on each card.

  recommend      user_id (a member in the training data) or user_items (영양제함 + 장바구니), inputs = the goals
                 asked for + the health info the member agreed to share (pregnancy, allergies, vegan)
  pairs          상품 상세 '함께 먹으면 좋은': viewing_item + user_id (데이터 속 회원) 또는 user_items (영양제함)
  similar_items  관심 '비슷한 상품': purpose "similar", user_items = 관심 상품 (학습 벡터의 코사인)
  ranking, and lists with nothing to go on (손님, 빈 영양제함): the site's popularity + the site's rules, as before.

Card notes: reasons from the rules SPiKE says it applied (Recommendation.items[].applied), in the site's words;
cautions (allergy, pregnancy, ingredients already taken) always checked by the site itself.
SPiKE has no rule for ingredients entered without a product (taking_ingredients): the site drops items whose main
ingredient is one of them (rule 4) after the list comes back.
When SPiKE cannot be reached the list falls back to the site's popularity + rules, with source "fallback".
"""

import logging

from .bundle import Bundle, Item
from .reference import Reference
from .reviews import DatasetReviews
from .rules import Context, Rules, context_from, josa, with_
from .schemas import IngredientOut, ItemOut, Note, Profile, Rec
from .spike import McpClient, SpikeDown, SpikeToolError

log = logging.getLogger("uvicorn.error")

# Rule names in SPiKE's supplement spec (mySPiKE-serving specs/supplement.json, version 2) -> the site's lifts
FIRED = {"보고 있는 상품과 같이 먹는 성분 올리기": "view_complement", "같이 먹는 성분 올리기": "complement",
         "산 브랜드 올리기": "brand"}
MAX_USER_ITEMS = 500
SLACK = 10                      # extra items asked for when the site drops some afterwards (taking_ingredients)


class Recommender:
    def __init__(self, bundle: Bundle, ref: Reference, reviews: DatasetReviews | None = None, images=None,
                 spike: McpClient | None = None):
        self.b, self.ref = bundle, ref
        self.reviews = reviews or DatasetReviews()
        self.images = images                    # images.ItemImages: 아마존 대표 이미지 주소
        self.spike = spike                      # None: SPiKE 를 쓰지 않음 (SPIKE_KEY 없음) -> 사이트의 인기 순 + 규칙
        self.rules = Rules(bundle, ref)
        pop = bundle.popularity
        self._pop_score = (pop - pop.mean()) / (pop.std() or 1.0)

    # ---------- what to send ----------
    def inputs(self, profile: Profile, goals=()) -> dict:
        """recommend 의 inputs. 건강 정보(임신·수유, 알레르기, 비건)는 동의했을 때만."""
        out = {}
        if goals:
            out["goals"] = [f"goal:{g}" for g in goals]
        if profile.health_consent:
            if profile.pregnancy != "none":
                out["pregnancy"] = [profile.pregnancy]
            if profile.allergens:
                out["allergies"] = sorted(profile.allergens)
            if profile.vegan:
                out["diet"] = ["vegan"]
        return out

    def basis(self, profile: Profile, items=()) -> dict:
        """user_id (학습 데이터의 회원) + items (영양제함·장바구니), 둘 다 없으면 {}"""
        out = {}
        if profile.user_id in self.b.user_row:
            out["user_id"] = profile.user_id
        given = [i for i in dict.fromkeys(items) if i in self.b.by_id][-MAX_USER_ITEMS:]
        if given:
            out["user_items"] = given
        return out

    def _spike(self, ctx: Context, profile: Profile, limit: int, **arguments) -> list[Rec]:
        """SPiKE recommend -> cards. Raises SpikeDown / SpikeToolError."""
        if self.spike is None:
            raise SpikeDown("SPiKE 를 쓰지 않음")
        taken = set(profile.taking_ingredients)
        res = self.spike.recommend(n=min(100, limit + (SLACK if taken else 0)), **arguments)
        s = self.rules.seen(ctx)
        rows = []
        for x in res.get("items") or []:
            it = self.b.by_id.get(x["item_id"])
            if it is None or (taken and self.rules.main(it.id) in taken):
                continue
            fired = {FIRED[a] for a in x.get("applied", []) if a in FIRED}
            rows.append((it, x["score"], self.rules.reasons(it, s, ctx, fired) + self.rules.cautions(it, s, ctx)))
        return self._out(rows[:limit])

    def _fallback(self, why: Exception, what: str) -> None:
        if self.spike is not None:
            log.warning("SPiKE %s 대신 사이트의 인기 순 + 규칙으로: %s", what, why)

    # ---------- lists ----------
    def recommend(self, profile: Profile, goals=(), extra_owned=(), limit=10) -> tuple[list[Rec], str]:
        """source: model (학습 데이터의 회원) / similar (영양제함·장바구니) / popular (기준 없음, 사이트의 인기 순) /
        fallback (기준은 있지만 SPiKE 를 쓰지 않거나 닿지 않아 사이트의 인기 순 + 규칙: 화면에 '대체 목록')"""
        ctx = context_from(profile, self.b, extra_owned=extra_owned, goals=goals)
        basis = self.basis(profile, [*profile.taking, *extra_owned])
        if basis:
            try:
                recs = self._spike(ctx, profile, limit, **basis, inputs=self.inputs(profile, goals))
                return recs, "model" if "user_id" in basis else "similar"
            except (SpikeDown, SpikeToolError) as e:
                self._fallback(e, "recommend")
        return self._out(self.rules.apply(self._pop_score.copy(), ctx, limit)), "fallback" if basis else "popular"

    def pairs(self, item_id: str, profile: Profile, limit=8) -> tuple[list[Rec], str]:
        """상품 상세 "함께 먹으면 좋은" (rules 10-12). source: spike / fallback"""
        ctx = context_from(profile, self.b, viewing=item_id)
        try:
            return self._spike(ctx, profile, limit, viewing_item=item_id, **self.basis(profile, profile.taking),
                               inputs=self.inputs(profile)), "spike"
        except (SpikeDown, SpikeToolError) as e:
            self._fallback(e, "pairs")
        return self._out(self.rules.apply(self._pop_score.copy(), ctx, limit)), "fallback"

    def ranking(self, limit=10) -> list[Rec]:
        ctx = Context()
        return self._out(self.rules.apply(self._pop_score.copy(), ctx, limit, owned_excluded=False))

    def similar_items(self, item_ids: list[str], profile: Profile, limit=8) -> tuple[list[Rec], str]:
        """관심 상품과 비슷한 상품 (학습 벡터의 코사인, 함께 먹는 성분 규칙 없음). source: spike / fallback"""
        ctx = context_from(profile, self.b)
        ctx.owned = []                                   # 관심 상품과 비슷한 상품: no complement logic
        given = [i for i in dict.fromkeys(item_ids) if i in self.b.by_id][-MAX_USER_ITEMS:]
        try:
            return self._spike(ctx, profile, limit, purpose="similar", user_items=given,
                               inputs=self.inputs(profile)), "spike"
        except (SpikeDown, SpikeToolError) as e:
            self._fallback(e, "similar")
        s = self._pop_score.copy()
        for i in given:
            s[self.b.by_id[i].row] = -1e9
        return self._out(self.rules.apply(s, ctx, limit)), "fallback"

    # ---------- per-item notes (관심 AI 코멘트, 장바구니 알림, 상세) ----------
    def item_notes(self, item_id: str, profile: Profile, extra_owned=()) -> list[Note]:
        b, ref, rules = self.b, self.ref, self.rules
        it = b.by_id[item_id]
        ctx = context_from(profile, b, extra_owned=[i for i in extra_owned if i != item_id])
        ctx.owned = [i for i in ctx.owned if i != item_id]
        owned = [b.by_id[i] for i in ctx.owned]
        owned_mains = {rules.main(o.id) for o in owned} - {None} | ctx.owned_ingredients
        owned_contains = set().union(*(b.contains_ing.get(o.id, set()) for o in owned)) | ctx.owned_ingredients
        main, ings = rules.main(item_id), b.contains_ing.get(item_id, set())
        notes: list[Note] = []

        if ings & (rules.blocked | rules.drugs):
            notes.append(Note(kind="caution", level="warn", text="국내에서 건강기능식품으로 살 수 없는 성분이 들어 있어요"))
        hit = rules.allergens_of(it) & ctx.allergens
        if hit:
            names = ", ".join(ref.allergen_names.get(a, a) for a in sorted(hit))
            notes.append(Note(kind="caution", level="warn", text=f"{names} 알레르기를 등록하셨어요. 원료를 확인해 주세요."))
        if main and main in owned_mains:
            src = next((o.name for o in owned if rules.main(o.id) == main), None)
            notes.append(Note(kind="caution", level="warn",
                              text=f"이미 {josa(ref.ko(main, main), '을', '를')} 드시고 있어요" + (f" ({src})" if src else "") + "."))
        else:
            other = ings & owned_contains
            if other:
                notes.append(Note(kind="caution", level="warn",
                                  text=f"드시는 영양제에도 {josa(', '.join(ref.ko(i, i) for i in sorted(other)), '이', '가')} 들어 있어요. 하루 합계를 확인해 보세요."))
        goes = rules.complements_of(owned_mains)
        if main and main in goes:
            notes.append(Note(kind="reason", level="good",
                              text=f"드시는 {with_(ref.ko(goes[main]))} 함께 먹으면 좋은 성분이에요."))
        goal_names = [ref.goals.get(g, g) for g in profile.goals if main in ref.goal_ingredients.get(g, set())]
        if goal_names:
            notes.append(Note(kind="reason", level="good", text=f"{goal_names[0]} 목표에 맞아요."))
        if ctx.pregnancy in ("pregnant", "lactating"):
            preg = rules.pregnancy_cautions(item_id)
            if preg:
                notes.append(Note(kind="caution", level="warn",
                                  text=f"식약처 주의사항: 임신·수유 중 섭취에 주의가 필요한 성분({', '.join(preg)})이 있어요."))
        if not notes:
            notes.append(Note(kind="reason", level="info", text="지금 드시는 영양제와 겹치는 성분이 없어요."))
        return notes

    def cautions_text(self, item_id: str) -> list[str]:
        """MFDS 섭취 시 주의사항 sentences for the item's main ingredient."""
        main = self.rules.main(item_id)
        return list(dict.fromkeys(r["caution"] for r in self.ref.cautions.get(main or "", []) if r["caution"]))[:3]

    # ---------- output ----------
    def item_out(self, it: Item) -> ItemOut:
        ref, main = self.ref, self.b.main_ing.get(it.id)
        main_name = it.one("has_main_ingredient")
        return ItemOut(
            id=it.id, name=it.name, brand=it.one("made_by_brand"),
            main=IngredientOut(id=main, name=ref.ko(main, main_name or "")) if (main or main_name) else None,
            ingredients=[ref.ko(i, i) for i in sorted(self.b.contains_ing.get(it.id, set()))],
            form=it.one("has_form"), category=it.one("in_category"), intended_for=it.many("intended_for"),
            review_count=(st := self.reviews.of(it.id)).count, rating_avg=st.avg,
            image=self.images.get(it.id) if self.images else None,
            **self._price(it.id))

    def _price(self, item_id: str) -> dict:
        if not self.images:
            return {}
        usd, est = self.images.price_usd(item_id)
        return {"price_usd": usd, "price_estimated": est, "price": self.images.krw(usd)}

    def _out(self, rows) -> list[Rec]:
        return [Rec(item=self.item_out(it), score=round(s, 3), notes=n) for it, s, n in rows]
