"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import Header from "@/components/Header";
import { AlertIcon, CheckIcon, CloseIcon } from "@/components/Icons";
import { price, Thumb } from "@/components/ProductCard";
import FallbackNote from "@/components/FallbackNote";
import { krw, usd } from "@/lib/orders";
import { api } from "@/lib/api";
import { useStore } from "@/lib/store";
import LoginPrompt from "@/components/LoginPrompt";
import type { Note, Rec } from "@/lib/types";

export default function CartPage() {
  const store = useStore();
  const { cart, profile, ready } = store;
  const [notes, setNotes] = useState<Record<string, Note[]>>({});
  const [adds, setAdds] = useState<Rec[]>([]);
  const [addsSource, setAddsSource] = useState("");
  const ids = useMemo(() => cart.map((c) => c.item.id), [cart]);

  useEffect(() => {
    if (!ready || ids.length === 0) return;
    api
      .cartCheck(profile, ids)
      .then((r) => {
        setNotes(r.notes);
        setAdds(r.adds);
        setAddsSource(r.source);
      })
      .catch(() => {});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ready, ids.join(","), JSON.stringify(profile)]);

  const warnings = cart.flatMap((c) => (notes[c.item.id] ?? []).map((n) => ({ name: c.item.name, n })));
  const allergyChecked = profile.health_consent && profile.allergens.length > 0;
  const allergyHits = warnings.filter((w) => w.n.text.includes("알레르기"));
  const totalKnown = cart.every((c) => c.item.price_usd != null && c.item.price != null);
  const totalUsd = cart.reduce((s, c) => s + (c.item.price_usd ?? 0) * c.qty, 0);
  const total = cart.reduce((s, c) => s + (c.item.price ?? 0) * c.qty, 0);

  return (
    <>
      <Header />
      <div className="mx-auto flex max-w-[1240px] flex-wrap items-start gap-8 px-5 pb-40 pt-10 md:px-8">
        <main className="flex min-w-0 flex-[999_1_560px] flex-col gap-6">
          <h1 className="text-[28px] font-extrabold">
            장바구니 <span className="text-brand">{cart.length}</span>
          </h1>
          {store.ready && !store.loggedIn && <LoginPrompt what="장바구니" />}
          {store.loggedIn && cart.length === 0 && <p className="rounded-xl bg-soft p-6 text-center text-ink-2">장바구니가 비어 있어요.</p>}

          {cart.length > 0 && (
            <div className="flex flex-col gap-2.5">
              {warnings
                .filter((w) => !w.n.text.includes("알레르기"))
                .map((w, i) => (
                  <div key={i} role="status" className="flex items-start gap-3 rounded-[14px] bg-warn-bg px-4 py-3.5 text-sm leading-relaxed">
                    <AlertIcon className="mt-0.5 flex-none text-warn" />
                    <div className="flex flex-col">
                      <b className="text-warn">성분이 겹쳐요</b>
                      <span>‘{w.name}’ — {w.n.text}</span>
                    </div>
                  </div>
                ))}
              {allergyHits.map((w, i) => (
                <div key={`a${i}`} role="status" className="flex items-start gap-3 rounded-[14px] bg-warn-bg px-4 py-3.5 text-sm">
                  <AlertIcon className="mt-0.5 flex-none text-warn" />
                  <span>‘{w.name}’ — {w.n.text}</span>
                </div>
              ))}
              {allergyChecked && allergyHits.length === 0 && (
                <div role="status" className="flex items-center gap-3 rounded-[14px] bg-mint px-4 py-3.5 text-sm">
                  <CheckIcon className="text-brand-ink" />
                  <span>
                    <b className="text-brand-ink">알레르기 확인 완료</b> · 등록하신 알레르기 성분이 든 상품은 없어요
                  </span>
                </div>
              )}
            </div>
          )}

          <ul className="border-t border-line">
            {cart.map((c) => (
              <li key={c.item.id} className="flex flex-wrap items-center gap-4 border-b border-line py-5">
                <Thumb size={88} src={c.item.image} />
                <div className="flex min-w-0 flex-[1_1_220px] flex-col gap-1">
                  <span className="text-xs text-muted">
                    {c.item.brand} · 주성분 {c.item.main?.name}
                  </span>
                  <Link href={`/products/${c.item.id}`} className="text-base font-medium">
                    {c.item.name}
                  </Link>
                  {(notes[c.item.id] ?? []).length > 0 && <span className="text-xs font-bold text-warn">성분 겹침 확인</span>}
                </div>
                <div className="flex items-center rounded-[10px] border border-line-2">
                  <button type="button" aria-label="수량 줄이기" className="h-10 w-10 text-lg" onClick={() => store.setQty(c.item.id, c.qty - 1)}>
                    −
                  </button>
                  <span className="w-8 text-center font-bold">{c.qty}</span>
                  <button type="button" aria-label="수량 늘리기" className="h-10 w-10 text-lg" onClick={() => store.setQty(c.item.id, c.qty + 1)}>
                    +
                  </button>
                </div>
                <b className="w-28 text-right">{price(c.item)}</b>
                <button type="button" aria-label="삭제" className="grid h-11 w-11 place-items-center text-muted" onClick={() => store.removeFromCart(c.item.id)}>
                  <CloseIcon />
                </button>
              </li>
            ))}
          </ul>

          {adds.length > 0 && (
            <section className="mt-4 flex flex-col gap-3.5">
              <h2 className="text-xl font-extrabold">함께 사면 좋은 영양제</h2>
              <FallbackNote show={addsSource === "fallback"} />
              <div className="grid grid-cols-[repeat(auto-fill,minmax(min(260px,100%),1fr))] gap-3">
                {adds.map((r) => (
                  <div key={r.item.id} className="card flex items-center gap-3 rounded-[14px] p-3">
                    <Thumb size={56} src={r.item.image} />
                    <Link href={`/products/${r.item.id}`} className="flex min-w-0 flex-1 flex-col">
                      <span className="text-xs font-bold text-brand-ink">{r.notes[0]?.text ?? r.item.main?.name}</span>
                      <span className="line-clamp-2 text-sm">{r.item.name}</span>
                    </Link>
                    <button
                      type="button"
                      aria-label="장바구니에 담기"
                      onClick={() => store.addToCart(r.item)}
                      className="grid h-11 w-11 place-items-center rounded-[10px] border border-mint-line text-xl text-brand-ink"
                    >
                      +
                    </button>
                  </div>
                ))}
              </div>
            </section>
          )}
        </main>

        <aside className="card flex w-full max-w-[380px] flex-[1_1_300px] flex-col gap-3.5 rounded-[20px] p-6">
          <h2 className="text-lg font-extrabold">결제 정보</h2>
          <div className="flex justify-between text-[15px]">
            <span className="text-muted">상품 금액</span>
            <span>{totalKnown ? usd(totalUsd) : "가격 정보 없음"}</span>
          </div>
          <div className="flex justify-between text-[15px]">
            <span className="text-muted">배송비</span>
            <span>무료</span>
          </div>
          {totalKnown && (
            <div className="flex justify-between text-[15px] font-bold">
              <span>결제 금액 (원화)</span>
              <span>{krw(total)}</span>
            </div>
          )}
          <div className="h-px bg-line" />
          {cart.length > 0 ? (
            <Link href="/checkout" className="btn btn-primary h-[54px] text-base">
              주문하기
            </Link>
          ) : (
            <button type="button" className="btn btn-primary h-[54px] text-base" disabled>
              주문하기
            </button>
          )}
          <Link href="/orders" className="flex min-h-11 items-center justify-center text-[13px] text-muted underline">
            지난 주문 내역 보기
          </Link>
        </aside>
      </div>
    </>
  );
}
