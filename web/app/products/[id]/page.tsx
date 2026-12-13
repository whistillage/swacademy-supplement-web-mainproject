"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import AgentChat from "@/components/AgentChat";
import Header from "@/components/Header";
import { HeartIcon, PillIcon } from "@/components/Icons";
import ProductCard, { price } from "@/components/ProductCard";
import FallbackNote from "@/components/FallbackNote";
import { api } from "@/lib/api";
import { useStore } from "@/lib/store";
import { askAgent } from "@/components/AgentDock";
import { pushRecent } from "@/lib/recent";
import type { Item, Note, Rec, Review, ReviewDigest, ReviewSort, ReviewSummary } from "@/lib/types";

function Stars({ value, onChange }: { value: number; onChange?: (n: number) => void }) {
  return (
    <div className="flex gap-1" role={onChange ? "radiogroup" : undefined} aria-label="별점">
      {[1, 2, 3, 4, 5].map((n) =>
        onChange ? (
          <button
            key={n}
            type="button"
            role="radio"
            aria-checked={value === n}
            aria-label={`${n}점`}
            onClick={() => onChange(n)}
            className={`text-[26px] leading-none ${n <= value ? "text-[#e0b100]" : "text-[#d8dcda]"}`}
          >
            ★
          </button>
        ) : (
          <span key={n} aria-hidden className={n <= value ? "text-[#b08600]" : "text-[#d8dcda]"}>
            ★
          </span>
        ),
      )}
    </div>
  );
}

const PAGE = 20;
const SORTS: [ReviewSort, string][] = [["recent", "최신순"], ["rating_high", "별점 높은순"], ["rating_low", "별점 낮은순"]];

/** 평균 별점과 별점별 막대 */
function SummaryBox({ s }: { s: ReviewSummary }) {
  const max = Math.max(...s.dist, 1);
  return (
    <div className="card flex flex-wrap items-center gap-5 p-4">
      <div className="flex flex-col items-center">
        <b className="text-3xl font-extrabold">{s.avg?.toFixed(1)}</b>
        <span className="text-[#f0a020]" aria-hidden>
          {"★".repeat(Math.round(s.avg ?? 0))}
          <span className="text-line-2">{"★".repeat(5 - Math.round(s.avg ?? 0))}</span>
        </span>
        <span className="mt-1 text-xs text-muted">
          아마존 {s.amazon.toLocaleString("ko-KR")}
          {s.members > 0 && ` · 회원 ${s.members.toLocaleString("ko-KR")}`}
        </span>
      </div>
      <ul className="flex min-w-[180px] flex-1 flex-col gap-1 text-xs text-muted" aria-label="별점 분포">
        {[5, 4, 3, 2, 1].map((star) => (
          <li key={star} className="flex items-center gap-2">
            <span className="w-6">{star}점</span>
            <span className="h-2 flex-1 overflow-hidden rounded-full bg-soft">
              <span className="block h-full rounded-full bg-[#f0a020]" style={{ width: `${(s.dist[star - 1] / max) * 100}%` }} />
            </span>
            <span className="w-12 text-right">{s.dist[star - 1].toLocaleString("ko-KR")}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

/**
 * 리뷰 요약: 리뷰에서 자주 나온 이야기(효과·맛·크기·배송…)와 반복되는 표현을 모아서 보여 준다.
 * 좋은 반응 비율 막대를 누르면 실제 리뷰 원문 한 줄씩. 숫자는 서버가 읽은 리뷰에서 센 것.
 */
function DigestBox({ d, onAsk }: { d: ReviewDigest; onAsk: () => void }) {
  const [open, setOpen] = useState<string | null>(null);
  if (!d.enough) return null;
  return (
    <div className="flex flex-col gap-4 rounded-2xl border border-mint-line bg-[#f7faf8] p-5">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h3 className="text-[16px] font-extrabold">리뷰 요약</h3>
        <span className="text-[12px] text-muted">리뷰 {d.read.toLocaleString("ko-KR")}개를 읽고 정리했어요</span>
      </div>
      <p className="text-[14.5px] leading-relaxed text-ink">{d.summary}</p>

      {d.aspects.length > 0 && (
        <ul className="flex flex-col gap-1">
          {d.aspects.map((a) => {
            const on = open === a.name;
            const quote = a.good_quote || a.bad_quote;
            return (
              <li key={a.name} className="rounded-xl bg-white">
                <button
                  type="button"
                  aria-expanded={on}
                  disabled={!quote}
                  onClick={() => setOpen(on ? null : a.name)}
                  className="flex w-full items-center gap-3 px-3.5 py-2.5 text-left text-[14px]"
                >
                  <b className="w-16 flex-none">{a.name}</b>
                  <span className="h-2 flex-1 overflow-hidden rounded-full bg-[#f6d9cd]" aria-hidden>
                    <span className="block h-full rounded-full bg-brand" style={{ width: `${a.good_pct}%` }} />
                  </span>
                  <span className="w-[108px] flex-none text-right text-[12.5px] text-muted">
                    좋아요 <b className="text-brand-ink">{a.good_pct}%</b> · {a.mentions.toLocaleString("ko-KR")}회
                  </span>
                  {quote && <span className={`text-muted transition-transform ${on ? "rotate-180" : ""}`} aria-hidden>⌄</span>}
                </button>
                {on && (
                  <div className="flex flex-col gap-1.5 border-t border-line px-3.5 py-3 text-[13px] leading-relaxed text-ink-2">
                    {a.good_quote && (
                      <p>
                        <span className="mr-1.5 rounded bg-mint-2 px-1.5 py-0.5 text-[11px] font-bold text-brand-ink">좋았어요 · 원문</span>“{a.good_quote}”
                      </p>
                    )}
                    {a.bad_quote && (
                      <p>
                        <span className="mr-1.5 rounded bg-accent-bg px-1.5 py-0.5 text-[11px] font-bold text-accent-ink">아쉬웠어요 · 원문</span>“{a.bad_quote}”
                      </p>
                    )}
                  </div>
                )}
              </li>
            );
          })}
        </ul>
      )}

      {d.complaint && (
        <p className="text-[13.5px] text-ink-2">
          <b className="text-accent-ink">아쉬운 점</b> · ‘{d.complaint.name}’ 이야기가 가장 많았어요 ({d.complaint.count.toLocaleString("ko-KR")}회)
        </p>
      )}

      {d.phrases.length > 0 && (
        <div className="flex flex-col gap-2">
          <b className="text-[13.5px]">자주 나온 표현</b>
          <div className="flex flex-wrap gap-1.5">
            {d.phrases.map((p) => (
              <span key={p.text} className="rounded-full border border-line-2 bg-white px-3 py-1 text-[13px] text-ink">
                {p.lang === "en" ? `“${p.text}”` : p.text} <span className="text-muted">{p.count.toLocaleString("ko-KR")}</span>
              </span>
            ))}
          </div>
        </div>
      )}

      <button type="button" onClick={onAsk} className="self-start text-[13.5px] font-bold text-brand-ink">
        AI 도우미에게 리뷰 더 물어보기 ›
      </button>
    </div>
  );
}

export default function ProductPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const store = useStore();
  const { profile, ready, wishlist } = store;
  const [item, setItem] = useState<Item | null>(null);
  const [cautions, setCautions] = useState<string[]>([]);
  const [notes, setNotes] = useState<Note[]>([]);
  const [pairs, setPairs] = useState<Rec[]>([]);
  const [pairsSource, setPairsSource] = useState("");
  const [reviews, setReviews] = useState<Review[]>([]);
  const [summary, setSummary] = useState<ReviewSummary | null>(null);
  const [digest, setDigest] = useState<ReviewDigest | null>(null);
  const [imgBroken, setImgBroken] = useState(false);
  const [sort, setSort] = useState<ReviewSort>("recent");
  const [moreBusy, setMoreBusy] = useState(false);
  const [qty, setQty] = useState(1);
  const [draft, setDraft] = useState({ rating: 5, text: "" });
  const [editing, setEditing] = useState<string | null>(null);
  const [missing, setMissing] = useState(false);
  const [reviewError, setReviewError] = useState("");
  const [canWrite, setCanWrite] = useState<"login" | "not_delivered" | "already" | "ok">("login");

  useEffect(() => {
    api
      .item(id)
      .then((r) => {
        setItem(r.item);
        setCautions(r.cautions);
      })
      .catch(() => setMissing(true));
  }, [id]);

  // 최근 본 상품에 넣는다 (AI 도우미가 "방금 전 상품"을 알아듣게)
  useEffect(() => {
    if (!store.ready || !item) return;
    pushRecent(store.me?.id ?? "guest", item.id);
  }, [store.ready, store.me?.id, item]);

  useEffect(() => {
    setDigest(null);
    api.reviewDigest(id).then(setDigest).catch(() => {});
  }, [id]);

  useEffect(() => {
    if (!store.ready) return;
    api.reviews(id, 0, PAGE, sort).then(setReviews).catch(() => {});
    api.reviewSummary(id).then(setSummary).catch(() => {});
    api.reviewStatus(id).then((r) => setCanWrite(r.reason)).catch(() => {});
  }, [id, store.ready, store.loggedIn, sort]);

  const moreReviews = async () => {
    setMoreBusy(true);
    try {
      const next = await api.reviews(id, reviews.length, PAGE, sort);
      setReviews((rs) => [...rs, ...next.filter((n) => !rs.some((r) => r.id === n.id))]);
    } finally {
      setMoreBusy(false);
    }
  };
  const refreshSummary = () => api.reviewSummary(id).then(setSummary).catch(() => {});

  useEffect(() => {
    if (!ready) return;
    api
      .itemContext(id, profile)
      .then((r) => {
        setNotes(r.notes);
        setPairs(r.pairs);
        setPairsSource(r.source);
      })
      .catch(() => {});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id, ready, JSON.stringify(profile)]);

  if (missing) {
    return (
      <>
        <Header withSearch />
        <p className="p-10 text-center text-muted">상품을 찾지 못했어요.</p>
      </>
    );
  }

  const wished = wishlist.some((w) => w.id === id);
  const mineExists = reviews.some((r) => r.mine);

  const saveReview = async () => {
    if (!draft.text.trim()) return;
    setReviewError("");
    try {
      if (editing) {
        const r = await api.editReview(id, editing, draft);
        setReviews((rs) => rs.map((x) => (x.id === editing ? r : x)));
        setEditing(null);
        refreshSummary();
      } else {
        const r = await api.addReview(id, draft);
        setReviews((rs) => [r, ...rs]);
        setCanWrite("already");
        refreshSummary();
      }
      setDraft({ rating: 5, text: "" });
    } catch (e) {
      setReviewError(e instanceof Error ? e.message : "저장하지 못했어요");
    }
  };

  const removeReview = async (rid: string) => {
    await api.deleteReview(id, rid);
    setReviews((rs) => rs.filter((x) => x.id !== rid));
    refreshSummary();
  };

  const reason = notes.filter((n) => n.kind === "reason");
  const warn = notes.filter((n) => n.kind === "caution");

  return (
    <>
      <Header withSearch />
      <div className="mx-auto flex max-w-[1360px] flex-wrap items-start gap-8 px-5 pb-32 pt-7 md:px-8">
        <main className="flex min-w-0 flex-[999_1_560px] flex-col gap-11">
          <section className="flex flex-wrap gap-9">
            {item?.image && !imgBroken ? (
              <div className="relative aspect-square max-w-[440px] flex-[1_1_320px] self-start overflow-hidden rounded-[20px] border border-line bg-white">
                {/* eslint-disable-next-line @next/next/no-img-element -- 아마존 CDN 주소를 그대로 */}
                <img src={item.image} alt={item.name} referrerPolicy="no-referrer" onError={() => setImgBroken(true)} className="absolute inset-0 h-full w-full object-contain p-[8%]" />
              </div>
            ) : (
              <div className="grid aspect-square max-w-[440px] flex-[1_1_320px] place-items-center rounded-[20px] bg-tile text-[#7faf98]">
                <PillIcon size={120} strokeWidth={1} />
              </div>
            )}
            <div className="flex min-w-0 flex-[1_1_340px] flex-col gap-4">
              <span className="text-sm text-muted">
                {[item?.brand, item?.form, item?.category].filter(Boolean).join(" · ")}
              </span>
              <h1 className="text-[28px] font-extrabold leading-tight tracking-tight">{item?.name ?? "…"}</h1>
              <div className="flex flex-wrap gap-1.5">
                {item?.main && (
                  <span className="rounded-md bg-mint-2 px-2.5 py-1 text-[13px] font-bold text-brand-ink">주성분 {item.main.name}</span>
                )}
                {item?.ingredients
                  .filter((n) => n !== item.main?.name)
                  .map((n) => (
                    <span key={n} className="rounded-md bg-soft px-2.5 py-1 text-[13px] text-ink-2">
                      {n}
                    </span>
                  ))}
              </div>
              {item && (
                <div className="flex flex-col gap-0.5">
                  <span className="text-[26px] font-extrabold">{price(item)}</span>
                  {item.price != null && (
                    <span className="text-[13px] text-muted">
                      결제 금액 {item.price.toLocaleString("ko-KR")}원
                      {item.price_estimated ? " · 아마존 가격이 없어 같은 분류의 중간 가격으로 보여 드려요" : " · 아마존 가격 기준"}
                    </span>
                  )}
                </div>
              )}

              <div className="flex flex-col gap-2.5 rounded-[14px] bg-panel p-4 text-sm leading-relaxed">
                {reason.map((n, i) => (
                  <div key={i} className="flex gap-2.5">
                    <b className="w-[72px] flex-none text-brand-ink">추천 이유</b>
                    <span>{n.text}</span>
                  </div>
                ))}
                {warn.map((n, i) => (
                  <div key={i} className="flex gap-2.5">
                    <b className="w-[72px] flex-none text-warn">확인해요</b>
                    <span>{n.text}</span>
                  </div>
                ))}
                <div className="flex gap-2.5">
                  <b className="w-[72px] flex-none text-ink-2">섭취 주의</b>
                  <span>{cautions[0] ?? "식약처 원료별 주의사항이 등록되지 않은 성분이에요."}</span>
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-3.5">
                <span className="text-sm text-muted">수량</span>
                <div className="flex items-center rounded-xl border border-line-2">
                  <button type="button" aria-label="수량 줄이기" className="h-11 w-11 text-xl" onClick={() => setQty((q) => Math.max(1, q - 1))}>
                    −
                  </button>
                  <span className="w-10 text-center font-bold" aria-live="polite">
                    {qty}
                  </span>
                  <button type="button" aria-label="수량 늘리기" className="h-11 w-11 text-xl" onClick={() => setQty((q) => q + 1)}>
                    +
                  </button>
                </div>
              </div>
              <div className="flex flex-wrap gap-2.5">
                <button
                  type="button"
                  aria-label={wished ? "관심 상품에서 빼기" : "관심 상품에 담기"}
                  aria-pressed={wished}
                  onClick={() => item && store.toggleWish(item)}
                  className="grid h-[52px] w-[52px] place-items-center rounded-[14px] border border-line-2 text-brand"
                >
                  <HeartIcon filled={wished} />
                </button>
                <button type="button" className="btn btn-outline h-[52px] flex-[1_1_140px]" onClick={() => item && store.addToCart(item, qty)}>
                  장바구니
                </button>
                <button
                  type="button"
                  className="btn btn-primary h-[52px] flex-[1_1_140px]"
                  onClick={() => {
                    if (item) store.addToCart(item, qty);
                    router.push("/cart");
                  }}
                >
                  바로 구매
                </button>
              </div>
            </div>
          </section>

          <section className="flex flex-col gap-3.5">
            <h2 className="text-xl font-extrabold">함께 먹으면 좋은 영양제</h2>
            <FallbackNote show={pairsSource === "fallback"} />
            <div className="grid grid-cols-[repeat(auto-fill,minmax(min(170px,100%),1fr))] gap-3.5">
              {pairs.map((r) => (
                <ProductCard key={r.item.id} item={r.item} notes={r.notes} />
              ))}
            </div>
          </section>

          <section className="flex flex-col gap-4">
            <div className="flex items-baseline gap-2.5">
              <h2 className="text-xl font-extrabold">리뷰</h2>
              <span className="text-sm text-muted">{(summary?.count ?? reviews.length).toLocaleString("ko-KR")}개</span>
            </div>
            {summary && summary.count > 0 && <SummaryBox s={summary} />}
            {digest && <DigestBox d={digest} onAsk={() => askAgent("이 상품 리뷰에서 좋은 점이랑 아쉬운 점 정리해줘")} />}
            <p className="-mt-2 text-[13px] text-muted">구매하고 받은 분만 후기를 쓸 수 있어요.</p>
            {!store.loggedIn && (
              <p className="rounded-xl bg-soft p-4 text-sm text-ink-2">
                <Link href="/login" className="font-bold text-brand-ink">로그인</Link>하고 이 상품을 받으면 후기를 쓸 수 있어요.
              </p>
            )}
            {store.loggedIn && canWrite === "not_delivered" && !editing && (
              <p className="rounded-xl bg-soft p-4 text-sm text-ink-2">
                이 상품을 받은 뒤 <Link href="/orders" className="font-bold text-brand-ink">주문 내역</Link>에서 ‘받았어요’를 누르면 후기를 쓸 수 있어요.
              </p>
            )}
            {store.loggedIn && ((canWrite === "ok" && !mineExists) || editing) && (
            <form
              className="card flex flex-col gap-2.5 p-4"
              onSubmit={(e) => {
                e.preventDefault();
                saveReview();
              }}
            >
              <Stars value={draft.rating} onChange={(rating) => setDraft((d) => ({ ...d, rating }))} />
              <label className="flex flex-col gap-1.5 text-[13px] text-muted">
                {editing ? "리뷰 고치기" : "리뷰 쓰기"}
                <textarea
                  rows={3}
                  value={draft.text}
                  onChange={(e) => setDraft((d) => ({ ...d, text: e.target.value }))}
                  placeholder="복용 기간, 먹기 편한 정도 등을 남겨 주세요"
                  className="resize-y rounded-[10px] border border-line-2 px-3 py-2.5 text-sm text-ink outline-none focus:border-brand"
                />
              </label>
              <div className="flex justify-end gap-2">
                {editing && (
                  <button type="button" className="btn btn-line" onClick={() => { setEditing(null); setDraft({ rating: 5, text: "" }); }}>
                    취소
                  </button>
                )}
                <button type="submit" className="btn btn-dark">
                  {editing ? "저장" : "등록"}
                </button>
              </div>
              {reviewError && <p role="alert" className="text-sm text-warn">{reviewError}</p>}
            </form>
            )}
            {reviews.length > 0 && (
              <div className="flex gap-1.5 text-[13px]" role="group" aria-label="리뷰 정렬">
                {SORTS.map(([k, label]) => (
                  <button
                    key={k}
                    type="button"
                    aria-pressed={sort === k}
                    onClick={() => setSort(k)}
                    className={`min-h-9 rounded-full px-3 ${sort === k ? "bg-ink text-white" : "bg-soft text-ink-2"}`}
                  >
                    {label}
                  </button>
                ))}
              </div>
            )}
            <ul className="flex flex-col">
              {reviews.length === 0 && <li className="py-4 text-sm text-muted">아직 후기가 없어요.</li>}
              {reviews.map((r) => {
                const mine = r.mine;
                return (
                  <li key={r.id} className="flex flex-col gap-1.5 border-b border-[#f0f2f1] py-4">
                    <div className="flex items-center gap-2 text-[13px]">
                      <b>
                        {r.author}
                        {mine && " (나)"}
                      </b>
                      {r.source === "amazon" ? (
                        <span className="rounded bg-soft px-1.5 py-0.5 text-[11px] font-bold text-ink-2">
                          아마존{r.verified ? " 구매 인증" : ""}
                        </span>
                      ) : (
                        <span className="rounded bg-mint px-1.5 py-0.5 text-[11px] font-bold text-brand-ink">구매자</span>
                      )}
                      <Stars value={r.rating} />
                      <span className="text-muted">{new Date(r.created_at).toLocaleDateString("ko-KR")}</span>
                      {mine && (
                        <span className="ml-auto flex">
                          <button type="button" className="min-h-9 px-2 text-muted" onClick={() => { setEditing(r.id); setDraft({ rating: r.rating, text: r.text }); }}>
                            수정
                          </button>
                          <button type="button" className="min-h-9 px-2 text-muted" onClick={() => removeReview(r.id)}>
                            삭제
                          </button>
                        </span>
                      )}
                    </div>
                    {r.title && <p className="text-sm font-bold">{r.title}</p>}
                    <p className="whitespace-pre-line text-sm leading-relaxed">{r.text}</p>
                    {r.helpful > 0 && <p className="text-xs text-muted">{r.helpful.toLocaleString("ko-KR")}명에게 도움이 됐어요</p>}
                  </li>
                );
              })}
            </ul>
            {summary && reviews.length < summary.count && (
              <button type="button" className="btn btn-line self-center" disabled={moreBusy} onClick={moreReviews}>
                {moreBusy ? "불러오는 중…" : `리뷰 더 보기 (${reviews.length.toLocaleString("ko-KR")} / ${summary.count.toLocaleString("ko-KR")})`}
              </button>
            )}
          </section>
        </main>

        <aside className="w-full max-w-[400px] flex-[1_1_340px] md:sticky md:top-6">
          <AgentChat key={id} variant="panel" viewing={id} />
          <p className="mt-2 px-1 text-xs text-muted">
            <Link href="/cabinet" className="underline">영양제함</Link>에 넣은 영양제를 기준으로 답해요.
          </p>
        </aside>
      </div>
    </>
  );
}
