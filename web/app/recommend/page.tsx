"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import Header from "@/components/Header";
import ProductCard from "@/components/ProductCard";
import { GRID, SectionTitle, Skeleton } from "@/components/Section";
import FallbackNote from "@/components/FallbackNote";
import { askAgent } from "@/components/AgentDock";
import { api } from "@/lib/api";
import { GOALS, type GoalId } from "@/lib/goals";
import { useStore } from "@/lib/store";
import type { Rec } from "@/lib/types";

/** 내 추천: 지금 프로필 기준 추천. 위의 고민 칩으로 좁혀 볼 수 있다. */
export default function RecommendPage() {
  const store = useStore();
  const { profile, ready } = store;
  const [goal, setGoal] = useState<GoalId | null>(null);
  const [recs, setRecs] = useState<Rec[] | null>(null);
  const [source, setSource] = useState("");
  const [error, setError] = useState(false);
  const personal = Boolean(profile.user_id || profile.taking.length || profile.taking_ingredients.length);

  useEffect(() => {
    if (!ready) return;
    let live = true;
    setRecs(null);
    api
      .recommend(profile, { goals: goal ? [goal] : undefined, limit: 20 })
      .then((r) => {
        if (!live) return;
        setRecs(r.items);
        setSource(r.source);
      })
      .catch(() => {
        if (!live) return;
        setRecs([]);
        setError(true);
      });
    return () => {
      live = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ready, goal, JSON.stringify(profile)]);

  const name = profile.name ?? store.me?.nickname ?? "회원";
  const active = GOALS.find((g) => g.id === goal);

  return (
    <>
      <Header />
      <main className="mx-auto flex max-w-[1240px] flex-col gap-6 px-5 pb-40 pt-10 md:px-8">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div className="flex flex-col gap-1.5">
            <h1 className="text-[26px] font-extrabold tracking-[-0.035em]">{personal ? `${name}님께 맞춘 추천` : "내 추천"}</h1>
            <p className="text-[15px] text-muted">
              {personal
                ? `지금 드시는 영양제와 같은 성분은 빼고 골랐어요${source === "model" ? " (구매 기록 모델)" : ""}.`
                : "영양제함을 채우면 지금 드시는 것과 겹치지 않게 골라 드려요. 지금은 많이 찾는 상품을 보여 드려요."}
            </p>
            <FallbackNote show={source === "fallback"} />
          </div>
          {!personal && (
            <Link href="/cabinet" className="text-sm font-bold text-brand-ink">
              영양제함 채우기 ›
            </Link>
          )}
        </div>

        <div role="group" aria-label="건강 고민으로 좁히기" className="-mx-5 flex gap-2 overflow-x-auto px-5 pb-1 md:mx-0 md:flex-wrap md:px-0">
          {[{ id: null, label: "전체" } as const, ...GOALS].map((g) => {
            const on = g.id === goal;
            return (
              <button
                key={g.label}
                type="button"
                aria-pressed={on}
                onClick={() => setGoal(g.id)}
                className={`h-10 flex-none rounded-full border px-4 text-[14.5px] ${on ? "border-slate bg-slate font-bold text-white" : "border-line-2 bg-white text-ink hover:border-[#b9c4be]"}`}
              >
                {g.label}
              </button>
            );
          })}
        </div>

        {error && <p className="rounded-xl bg-warn-bg px-4 py-3 text-sm text-warn">추천을 불러오지 못했어요. 추천 서버(FastAPI)가 켜져 있는지 확인해 주세요.</p>}
        <SectionTitle
          title={active ? `${active.label} 고민에 맞는 영양제` : "추천 영양제"}
          sub={recs ? `${recs.length}개` : undefined}
        >
          {active && (
            <button type="button" className="text-sm font-bold text-brand-ink" onClick={() => askAgent(active.ask)}>
              AI 도우미에게 자세히 묻기 ›
            </button>
          )}
        </SectionTitle>
        <div className={GRID}>
          {recs === null ? <Skeleton /> : recs.map((r) => <ProductCard key={r.item.id} item={r.item} notes={r.notes} />)}
        </div>
      </main>
    </>
  );
}
