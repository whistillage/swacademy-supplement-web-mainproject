"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import Header from "@/components/Header";
import ProductCard, { Thumb } from "@/components/ProductCard";
import HomeBanner from "@/components/HomeBanner";
import ProductBrowser from "@/components/ProductBrowser";
import { BottleIcon } from "@/components/Icons";
import GoalIcon3D from "@/components/GoalIcon3D";
import { askAgent } from "@/components/AgentDock";
import { GRID, SectionTitle, Skeleton } from "@/components/Section";
import FallbackNote from "@/components/FallbackNote";
import { GOALS, type GoalId } from "@/lib/goals";
import { api } from "@/lib/api";
import { daysLeft, useStore } from "@/lib/store";
import type { Rec } from "@/lib/types";

const STEPS = [
  ["01", "성분 단위로 겹침 확인", "드시는 제품의 성분과 함량을 합산해 상한 섭취량을 넘지 않게 걸러요."],
  ["02", "기능성 원료 기준", "인정된 기능성 원료를 근거로 쓰고, 상품마다 근거를 보여 드려요."],
  ["03", "비슷한 사용자의 실제 리뷰", "나이·목표·복용 이력이 비슷한 사람들의 구매 후기를 먼저 보여 드려요."],
] as const;

export default function Home() {
  const store = useStore();
  const { profile, cabinet, ready } = store;
  const [recs, setRecs] = useState<Rec[] | null>(null);
  const [source, setSource] = useState<string>("");
  const [ranking, setRanking] = useState<Rec[]>([]);
  const [error, setError] = useState(false);
  const [goal, setGoal] = useState<GoalId | null>(null);
  const [goalRecs, setGoalRecs] = useState<Rec[] | null>(null);
  const [todayPool, setTodayPool] = useState<Rec[] | null>(null);
  const [names, setNames] = useState<{ goals: Record<string, string>; allergens: Record<string, string> }>({ goals: {}, allergens: {} });
  const personal = Boolean(profile.user_id || profile.taking.length || profile.taking_ingredients.length);

  useEffect(() => {
    if (!ready) return;
    api.ranking(9).then(setRanking).catch(() => setError(true));
    // 오늘의 추천: 지금 프로필 기준 추천 20개 중에서 날짜마다 다른 5개
    api
      .recommend(profile, { limit: 20 })
      .then((r) => setTodayPool(r.items))
      .catch(() => setTodayPool([]));
    if (personal) {
      api
        .recommend(profile, { limit: 5 })
        .then((r) => {
          setRecs(r.items);
          setSource(r.source);
        })
        .catch(() => setError(true));
    } else setRecs([]);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ready, JSON.stringify(profile)]);

  // 건강 고민: 처음엔 회원 목표 중 첫 번째(없으면 '면역'). 누르면 그 고민에 맞는 상품을 아래에 보여 준다.
  const myGoal = GOALS.find((g) => (profile.goals as string[]).includes(g.id))?.id ?? GOALS[0].id;
  const activeGoal = GOALS.find((g) => g.id === (goal ?? myGoal)) ?? GOALS[0];
  useEffect(() => {
    if (!ready) return;
    let live = true;
    setGoalRecs(null);
    api
      .recommend(profile, { goals: [activeGoal.id], limit: 5 })
      .then((r) => live && setGoalRecs(r.items))
      .catch(() => {
        if (!live) return;
        setGoalRecs([]);
        setError(true);
      });
    return () => {
      live = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ready, activeGoal.id, JSON.stringify(profile)]);

  useEffect(() => {
    api
      .meta()
      .then((m) => setNames({ goals: Object.fromEntries(m.goals.map((o) => [o.id, o.name])), allergens: Object.fromEntries(m.allergens.map((o) => [o.id, o.name])) }))
      .catch(() => {});
  }, []);

  // 곧 다 드실 상품: 남은 날짜를 아는 상품을 적게 남은 순으로 (재구매 알림은 카드에서 켜고 끈다)
  const running = cabinet
    .filter((c) => daysLeft(c) != null)
    .sort((a, b) => (daysLeft(a) ?? 0) - (daysLeft(b) ?? 0))
    .slice(0, 2);

  const today = (() => {
    if (!todayPool) return null;
    const shown = new Set((recs ?? []).map((r) => r.item.id));
    const pool = todayPool.filter((r) => !shown.has(r.item.id));
    if (pool.length <= 5) return pool;
    const d = new Date();
    const seed = Math.floor((Date.UTC(d.getFullYear(), d.getMonth(), d.getDate()) / 86400000) % pool.length);
    return Array.from({ length: 5 }, (_, k) => pool[(seed + k * 3) % pool.length]).filter((r, k, a) => a.findIndex((x) => x.item.id === r.item.id) === k);
  })();

  const age = (() => {
    if (!profile.birth) return null;
    const y = new Date().getFullYear() - Number(profile.birth.slice(0, 4));
    if (!Number.isFinite(y) || y < 10) return null;
    return `${Math.floor(y / 10) * 10}대${profile.sex === "female" ? " 여성" : profile.sex === "male" ? " 남성" : ""}`;
  })();
  const takingNames = cabinet.map((c) => c.item.main?.name).filter(Boolean).slice(0, 2).join(", ");
  const goalNames = profile.goals.map((g) => names.goals[g] ?? GOALS.find((x) => x.id === g)?.label ?? g).slice(0, 2).join(", ");
  const allergenNames = profile.health_consent ? profile.allergens.map((a) => names.allergens[a] ?? a).slice(0, 2).join(", ") : "";
  const display = profile.name ?? store.me?.nickname ?? null;
  const basis = [
    profile.taking.length ? `복용 중 ${cabinet.map((c) => c.item.main?.name).filter(Boolean).slice(0, 2).join(", ")}` : null,
    profile.goals.length ? `목표 ${profile.goals.length}개` : null,
    profile.health_consent && profile.allergens.length ? "알레르기" : null,
  ].filter(Boolean);

  return (
    <>
      <Header />
      <section aria-label="메인" className="bg-[#f4f7f5] pb-12 pt-6">
        <div className="mx-auto flex max-w-[1240px] flex-wrap items-stretch gap-5 px-5 md:px-8">
          <div className="min-w-0 flex-[999_1_640px]">
            <HomeBanner picks={ranking.map((r) => r.item)} />
          </div>
          <div className="flex min-w-0 flex-[1_1_320px] flex-col gap-4">
            <aside className="flex flex-col gap-3 rounded-3xl bg-white p-5 shadow-[0_1px_0_#e3ebe6]">
              <div>
                <h2 className="text-[17px] font-extrabold">곧 다 드실 상품</h2>
                <p className="mt-0.5 text-[12.5px] text-muted">구매일과 하루 섭취량으로 계산했어요</p>
              </div>
              {running.length === 0 && (
                <div className="flex flex-col items-center gap-2.5 rounded-2xl bg-[#f6f8f6] px-4 py-6 text-center">
                  <span className="grid h-16 w-16 place-items-center rounded-full bg-mint-2 text-brand" aria-hidden>
                    <BottleIcon size={30} />
                  </span>
                  <b className="text-[15px] text-ink-strong">
                    {!store.loggedIn ? "로그인하고 영양제함을 채워 보세요" : cabinet.length ? "한 통 기간을 넣어 주세요" : "영양제함을 채워 주세요"}
                  </b>
                  <p className="text-[13px] leading-relaxed text-muted">
                    {cabinet.length ? "한 통 기간을 넣으면 남은 날을 계산해 드려요" : "드시는 영양제를 넣으면 다 떨어지기 전에 알려 드려요"}
                  </p>
                  <Link href={store.loggedIn ? "/cabinet" : "/login"} className="btn btn-primary mt-1 !min-h-10 w-full !text-sm">
                    {!store.loggedIn ? "로그인" : cabinet.length ? "기간 넣기" : "영양제함 채우기"}
                  </Link>
                </div>
              )}
              {running.map((c) => {
                const left = daysLeft(c) ?? 0;
                const urgent = left <= 7;
                return (
                  <div key={c.item.id} className="flex flex-col gap-2.5 rounded-2xl bg-[#f7f8f5] p-3">
                    <div className="flex items-center gap-2.5">
                      <Thumb size={44} src={c.item.image} />
                      <div className="min-w-0 flex-1">
                        <div className="truncate text-[14px] font-semibold">{c.item.name}</div>
                        <div className="text-xs text-muted">약 {left}일분 남음{c.days ? ` · 한 통 ${c.days}일` : ""}</div>
                      </div>
                      <span className={`text-[13px] font-extrabold ${urgent ? "text-warn-bar" : "text-muted"}`}>D-{left}</span>
                    </div>
                    {c.days ? (
                      <span className="h-[5px] overflow-hidden rounded bg-[#e4e8e5]">
                        <span className={`block h-full ${urgent ? "bg-warn-bar" : "bg-brand"}`} style={{ width: `${Math.max(4, Math.min(100, (left / c.days) * 100))}%` }} />
                      </span>
                    ) : null}
                    <div className="flex gap-1.5">
                      <button type="button" aria-pressed={c.reorder} onClick={() => store.toggleReorder(c.item.id)} className={`h-[38px] flex-1 rounded-[10px] border text-[13px] font-semibold ${c.reorder ? "border-brand bg-mint text-brand-ink" : "border-line-2 bg-white text-ink"}`}>
                        {c.reorder ? "알림 켜짐" : "알림 받기"}
                      </button>
                      <button type="button" onClick={() => store.addToCart(c.item)} className="h-[38px] flex-1 rounded-[10px] bg-slate text-[13px] font-bold text-white hover:bg-slate-2">
                        바로 재구매
                      </button>
                    </div>
                  </div>
                );
              })}
            </aside>
            <aside className="flex flex-col gap-3.5 rounded-3xl bg-white p-5 shadow-[0_1px_0_#e3ebe6]">
              <div className="flex items-center gap-2.5">
                <span className="grid h-[34px] w-[34px] place-items-center rounded-full bg-mint-2 text-sm font-extrabold text-brand-ink">{display ? display.slice(0, 1) : "?"}</span>
                <h2 className="text-[17px] font-extrabold">{display ? `${display}님의 추천 기준` : "나의 추천 기준"}</h2>
              </div>
              {store.loggedIn || personal ? (
                <div className="flex flex-wrap gap-1.5 text-[13px]">
                  <span className="rounded-[9px] bg-[#eef6f1] px-2.5 py-1.5"><span className="text-muted">복용 중</span> <b>{takingNames || "없음"}</b></span>
                  <span className="rounded-[9px] bg-[#eef6f1] px-2.5 py-1.5"><span className="text-muted">목표</span> <b>{goalNames || "미설정"}</b></span>
                  {allergenNames && <span className="rounded-[9px] bg-warn-bg px-2.5 py-1.5"><span className="text-warn">알레르기</span> <b>{allergenNames}</b></span>}
                  {age && <span className="rounded-[9px] bg-soft px-2.5 py-1.5"><span className="text-muted">연령대</span> <b>{age}</b></span>}
                </div>
              ) : (
                <p className="text-sm leading-relaxed text-ink-2">로그인하고 건강 정보를 넣으면, 맞지 않는 성분은 빼고 추천해 드려요.</p>
              )}
              <Link href={store.loggedIn ? "/signup" : "/login"} className="btn btn-line !min-h-10 !text-sm">
                {store.loggedIn ? "건강 정보 수정" : "로그인하기"}
              </Link>
            </aside>
          </div>
        </div>
      </section>
      <main className="mx-auto flex max-w-[1240px] flex-col gap-16 px-5 pb-40 pt-12 md:px-8">
        {error && (
          <p role="alert" className="rounded-xl bg-warn-bg px-4 py-3 text-sm text-warn">
            추천 서버(FastAPI)에 연결하지 못했어요. api 폴더에서 서버를 켜 주세요: <code>uvicorn app.main:app --reload</code>
          </p>
        )}

        <section aria-labelledby="goals" className="flex flex-col gap-6">
          <SectionTitle id="goals" title="어떤 건강 고민이 있으세요?" />
          <div className="-mx-5 flex gap-3 overflow-x-auto px-5 pb-1 md:mx-0 md:grid md:grid-cols-10 md:gap-2 md:overflow-visible md:px-0">
            {GOALS.map((g) => {
              const on = g.id === activeGoal.id;
              return (
                <button
                  key={g.id}
                  type="button"
                  aria-pressed={on}
                  onClick={() => setGoal(g.id)}
                  className="group flex w-[84px] flex-none flex-col items-center gap-2.5 py-1 text-[14px] md:w-auto"
                >
                  <span
                    className={`grid h-[76px] w-[76px] place-items-center rounded-[24px] transition-all group-hover:-translate-y-0.5 ${
                      on
                        ? "bg-mint-2 shadow-[0_0_0_2px_var(--color-brand),0_10px_22px_-12px_rgba(55,120,88,.7)]"
                        : "bg-[#f4f8f5] shadow-[inset_0_0_0_1px_#e3ece6] group-hover:bg-mint"
                    }`}
                  >
                    <GoalIcon3D goal={g.id} size={42} />
                  </span>
                  <span className={`whitespace-nowrap ${on ? "font-bold text-brand-ink" : "font-medium text-ink-2"}`}>{g.label}</span>
                </button>
              );
            })}
          </div>
          <div className="mt-4 flex flex-col gap-5">
            <SectionTitle
              title={
                <>
                  <span className="text-brand">{activeGoal.label}</span> 고민에 맞는 영양제
                </>
              }
              sub={personal ? "지금 드시는 영양제와 겹치는 성분은 빼고 골랐어요" : "기능성 성분 기준으로 골랐어요"}
            >
              <button type="button" className="text-sm font-medium text-brand-ink" onClick={() => askAgent(activeGoal.ask)}>
                AI 도우미에게 자세히 묻기 ›
              </button>
            </SectionTitle>
            <div className={GRID}>
              {goalRecs === null ? (
                <Skeleton />
              ) : goalRecs.length === 0 ? (
                <p className="col-span-full rounded-xl bg-panel px-5 py-8 text-center text-sm text-muted">
                  이 고민에 맞는 상품을 아직 찾지 못했어요. AI 도우미에게 물어보세요.
                </p>
              ) : (
                goalRecs.map((r) => <ProductCard key={r.item.id} item={r.item} notes={r.notes} />)
              )}
            </div>
          </div>
        </section>

        <section id="today" className="flex scroll-mt-6 flex-col gap-5">
          <SectionTitle
            title="오늘의 추천"
            sub={personal ? "지금 드시는 영양제와 겹치지 않는 상품 중에서 매일 새로 골라요" : "많이 찾는 상품 중에서 매일 새로 골라요"}
          />
          <div className={GRID}>
            {today === null ? <Skeleton /> : today.map((r) => <ProductCard key={r.item.id} item={r.item} notes={r.notes} />)}
          </div>
        </section>

        <section aria-labelledby="browse" className="flex flex-col gap-5">
          <SectionTitle id="browse" title="성분별 상품 둘러보기" sub="성분을 고르고 원하는 순서로 정렬해 보세요" />
          <ProductBrowser mode="home" />
        </section>

        <section id="recs" className="flex scroll-mt-6 flex-col gap-5">
          <SectionTitle
            title={personal ? `${profile.name ?? "회원"}님께 맞춘 추천` : "영양제함을 채우면 맞춤 추천이 시작돼요"}
            sub={
              personal
                ? `추천 기준: ${basis.join(" · ") || "구매 기록"}${source === "model" ? " (구매 기록 모델)" : ""}`
                : "지금 드시는 영양제를 넣으면 같은 성분은 빼고, 함께 먹으면 좋은 것을 골라 드려요."
            }
          >
            {!personal && (
              <Link href="/cabinet" className="text-sm font-medium text-brand-ink">
                영양제함 채우기 ›
              </Link>
            )}
          </SectionTitle>
          <FallbackNote show={personal && source === "fallback"} />
          <div className={GRID}>
            {recs === null ? <Skeleton /> : recs.map((r) => <ProductCard key={r.item.id} item={r.item} notes={r.notes} />)}
          </div>
        </section>

        {/* 많이 찾는 영양제 순위는 헤더의 '인기' 한 줄로 옮겼다 */}
        <section className="flex flex-col gap-4">
          <SectionTitle title="oni는 이렇게 골라드려요" />
          <div className="grid grid-cols-[repeat(auto-fit,minmax(min(300px,100%),1fr))] gap-3">
            {STEPS.map(([n, t, d]) => (
              <div key={n} className="flex items-start gap-4 rounded-2xl bg-[#f4f7f5] p-5">
                <span className="grid h-10 w-10 flex-none place-items-center rounded-full bg-white text-sm font-extrabold text-brand-ink ring-[1.5px] ring-brand">{n}</span>
                <div>
                  <div className="text-[16px] font-extrabold">{t}</div>
                  <p className="mt-1 text-sm leading-relaxed text-muted">{d}</p>
                </div>
              </div>
            ))}
          </div>
        </section>
      </main>
    </>
  );
}
