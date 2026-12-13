"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import Header from "@/components/Header";
import { ChatIcon } from "@/components/Icons";
import ProductCard, { price, Thumb } from "@/components/ProductCard";
import FallbackNote from "@/components/FallbackNote";
import { api } from "@/lib/api";
import { useStore } from "@/lib/store";
import LoginPrompt from "@/components/LoginPrompt";
import type { Note, Rec } from "@/lib/types";

export default function WishlistPage() {
  const store = useStore();
  const { wishlist, profile, ready } = store;
  const [comments, setComments] = useState<Record<string, Note[]>>({});
  const [similar, setSimilar] = useState<Rec[]>([]);
  const [similarSource, setSimilarSource] = useState("");

  useEffect(() => {
    if (!ready || wishlist.length === 0) return;
    api
      .wishlist(profile, wishlist.map((w) => w.id))
      .then((r) => {
        setComments(r.comments);
        setSimilar(r.similar);
        setSimilarSource(r.source);
      })
      .catch(() => {});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ready, wishlist.length, JSON.stringify(profile)]);

  return (
    <>
      <Header />
      <main className="mx-auto flex max-w-[1240px] flex-col gap-12 px-5 pb-40 pt-10 md:px-8">
        <section className="flex flex-col gap-5">
          <div className="flex flex-col gap-1.5">
            <h1 className="text-[28px] font-extrabold">
              관심 상품 <span className="text-brand">{wishlist.length}</span>
            </h1>
            <p className="text-[15px] text-muted">상품마다 지금 드시는 영양제와 등록한 유의사항을 기준으로 AI가 한마디 남겨요</p>
          </div>
          {store.ready && !store.loggedIn && <LoginPrompt what="관심 상품" />}
          {store.loggedIn && wishlist.length === 0 && (
            <p className="rounded-xl bg-soft p-6 text-center text-ink-2">
              상품 상세에서 하트를 누르면 여기 모여요. <Link href="/" className="font-bold text-brand-ink">추천 보러 가기</Link>
            </p>
          )}
          <div className="grid grid-cols-[repeat(auto-fill,minmax(min(260px,100%),1fr))] gap-5">
            {wishlist.map((item) => {
              const notes = comments[item.id] ?? [];
              const warn = notes.find((n) => n.level === "warn");
              const main = warn ?? notes[0];
              return (
                <article key={item.id} className="card flex flex-col gap-3 rounded-[18px] p-3.5">
                  <Link href={`/products/${item.id}`} className="flex flex-col gap-2">
                    <Thumb className="!aspect-[4/3]" src={item.image} alt={item.name} />
                    <span className="text-xs text-muted">
                      {item.brand} · 주성분 {item.main?.name}
                    </span>
                    <span className="text-[15px] font-medium leading-snug">{item.name}</span>
                    <b>{price(item)}</b>
                  </Link>
                  <div className={`flex items-start gap-2 rounded-xl p-3 ${main?.level === "warn" ? "bg-warn-bg" : "bg-mint"}`}>
                    <ChatIcon size={18} className={`mt-0.5 flex-none ${main?.level === "warn" ? "text-warn" : "text-brand-ink"}`} />
                    <div className="flex flex-col gap-1 text-[13px] leading-relaxed">
                      {notes.length === 0 ? (
                        <span className="text-muted">AI 코멘트를 불러오는 중…</span>
                      ) : (
                        notes.map((n, i) => (
                          <span key={i} className={n.level === "warn" ? "text-warn" : ""}>
                            {n.text}
                          </span>
                        ))
                      )}
                    </div>
                  </div>
                  <div className="flex gap-2">
                    <button type="button" className="btn btn-line flex-1" onClick={() => store.toggleWish(item)}>
                      삭제
                    </button>
                    <button type="button" className="btn btn-primary flex-[2]" onClick={() => store.addToCart(item)}>
                      장바구니 담기
                    </button>
                  </div>
                </article>
              );
            })}
          </div>
        </section>
        {similar.length > 0 && (
          <section className="flex flex-col gap-3.5">
            <h2 className="text-xl font-extrabold">관심 상품과 비슷한 상품</h2>
            <FallbackNote show={similarSource === "fallback"} />
            <div className="grid grid-cols-[repeat(auto-fill,minmax(min(180px,100%),1fr))] gap-3.5">
              {similar.map((r) => (
                <ProductCard key={r.item.id} item={r.item} notes={r.notes} />
              ))}
            </div>
          </section>
        )}
      </main>
    </>
  );
}
