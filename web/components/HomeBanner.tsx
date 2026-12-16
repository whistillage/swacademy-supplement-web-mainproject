"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { useStore } from "@/lib/store";
import type { Item } from "@/lib/types";
import { useChat, type ChatMsg } from "@/lib/chat";
import { openAgent } from "./AgentDock";
import { BellIcon, CheckIcon, ChevronLeft, ChevronRight, CloseIcon, PauseIcon, PlayIcon, ShieldIcon } from "./Icons";
import { price, Thumb } from "./ProductCard";

const SLIDES = [
  { key: "brand", bg: "#edf3ef", leaf: "#c9ddd0" },
  { key: "safe", bg: "#24312e", leaf: "#3b4d47" },
  { key: "reorder", bg: "#eef2ef", leaf: "#cadbd0" },
] as const;

const QUICK = ["눈이 건조해요", "잠을 자주 깨요", "요즘 너무 피곤해요"];

/** 배경 캡슐·알약 선 그림 (장식) */
function Leaf({ className, color }: { className: string; color: string }) {
  return (
    <svg className={className} viewBox="0 0 120 120" fill="none" stroke={color} strokeWidth="1.4" strokeLinecap="round" aria-hidden>
      <g transform="rotate(-35 40 40)">
        <rect x="14" y="30" width="56" height="22" rx="11" />
        <path d="M42 30v22" />
      </g>
      <circle cx="88" cy="34" r="12" />
      <path d="M80 42l16-16" />
      <g transform="rotate(25 82 86)">
        <rect x="58" y="76" width="48" height="19" rx="9.5" />
        <path d="M82 76v19" />
      </g>
      <circle cx="30" cy="94" r="8" />
      <path d="M24.5 99.5l11-11" />
    </svg>
  );
}

/** 오른쪽 상품 칸: 두 줄을 위아래로 엇갈려 놓는다. */
function Tiles({ items }: { items: (Item | undefined)[] }) {
  const cols = [items.filter((_, k) => k % 2 === 0), items.filter((_, k) => k % 2 === 1)];
  return (
    <div className="pointer-events-auto absolute inset-y-0 right-[76px] hidden gap-3.5 xl:flex">
      {cols.map((col, c) => (
        <div key={c} className="flex flex-col gap-3.5" style={{ marginTop: c === 0 ? 50 : -54 }}>
          {col.map((it, k) =>
            it ? (
              <Link
                key={it.id}
                href={`/products/${it.id}`}
                aria-label={it.name}
                className="block h-[150px] w-[132px] flex-none overflow-hidden rounded-[22px] bg-white/90 p-2 shadow-[0_14px_30px_-20px_rgba(20,50,35,.55)] transition-transform hover:-translate-y-1"
              >
                <Thumb src={it.image} alt="" tone="bg-transparent" className="!aspect-auto h-full" />
              </Link>
            ) : (
              <span key={`e${k}`} className="block h-[150px] w-[132px] flex-none rounded-[22px] bg-white/60" />
            ),
          )}
        </div>
      ))}
    </div>
  );
}

/** 배너에서 물어본 대화: 내 질문과 도우미 답을 말풍선으로 (최근 6개) */
function Thread({ msgs, busy, onExpand }: { msgs: ChatMsg[]; busy: boolean; onExpand: () => void }) {
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => {
    end.current?.scrollIntoView({ block: "nearest" });
  }, [msgs.length, busy]);
  return (
    <div className="flex h-[360px] flex-col gap-3 overflow-y-auto rounded-2xl bg-white/90 p-5 text-[15.5px] leading-relaxed" aria-live="polite">
      {msgs.slice(-6).map((m, k) =>
        m.from === "me" ? (
          <p key={k} className="max-w-[85%] self-end rounded-[16px_16px_4px_16px] bg-slate px-4 py-2.5 text-white">
            {m.text}
          </p>
        ) : (
          <div key={k} className="flex max-w-[95%] flex-col items-start gap-1.5 self-start">
            <p className="rounded-[16px_16px_16px_4px] bg-mint px-4 py-2.5 text-ink">{m.text}</p>
            {m.table && m.table.rows.length > 0 && (
              <button type="button" onClick={onExpand} className="text-[13px] font-bold text-brand-ink">
                비교표 크게 보기 ›
              </button>
            )}
          </div>
        ),
      )}
      {busy && <p className="self-start rounded-[16px] bg-mint px-4 py-2.5 text-muted">찾는 중…</p>}
      <div ref={end} />
    </div>
  );
}

/** 배너 대화에서 도우미가 고른 상품 (오른쪽 상품 칸 자리를 바꿔 보여 준다) */
function Picks({ msg, busy, compact }: { msg?: ChatMsg; busy: boolean; compact?: boolean }) {
  const items = msg?.items ?? [];
  if (!busy && !items.length) return null;
  return (
    <div className={compact ? "flex flex-col gap-2 xl:hidden" : "absolute inset-y-0 right-[60px] z-10 hidden w-[292px] flex-col justify-center gap-3 xl:flex"}>
      {!compact && <b className="text-[14px] text-ink-strong">{busy ? "맞는 상품을 찾고 있어요" : "이 상품들을 골랐어요"}</b>}
      {busy && !items.length
        ? Array.from({ length: compact ? 2 : 3 }, (_, k) => <span key={k} className="h-[84px] animate-pulse rounded-2xl bg-white/70" />)
        : items.slice(0, compact ? 3 : 4).map((r, k) => (
            <Link
              key={r.item.id}
              href={`/products/${r.item.id}`}
              className="motion-safe-anim flex animate-[oni-fade_.4s_ease-out] items-center gap-3 rounded-2xl bg-white p-2.5 pr-3.5 shadow-[0_14px_30px_-22px_rgba(20,50,35,.6)] transition-transform hover:-translate-y-0.5"
            >
              <span className="relative flex-none">
                <Thumb size={compact ? 52 : 64} src={r.item.image} />
                <span className="absolute -left-1.5 -top-1.5 grid h-5 min-w-5 place-items-center rounded-full bg-brand px-1 text-[11px] font-bold text-white">{k + 1}</span>
              </span>
              <span className="flex min-w-0 flex-col gap-0.5">
                <span className="line-clamp-2 text-[13.5px] font-medium leading-snug text-ink-strong">{r.item.name}</span>
                {r.reason ? (
                  <span className="line-clamp-2 text-[12px] leading-snug text-brand-ink" title={r.reason}>{r.reason}</span>
                ) : (
                  <span className="truncate text-[12px] text-brand-ink">{r.notes.find((x) => x.kind === "reason")?.text ?? r.item.main?.name}</span>
                )}
                <span className="text-[13px] font-extrabold">{price(r.item)}</span>
              </span>
            </Link>
          ))}
    </div>
  );
}

/** 홈 맨 위 배너. 6초마다 넘어가고(일시정지 가능), 첫 장에서 바로 AI에게 묻거나 상품을 찾는다. */
export default function HomeBanner({ picks }: { picks: Item[] }) {
  const { loggedIn } = useStore();
  const router = useRouter();
  const [i, setI] = useState(0);
  const [paused, setPaused] = useState(false);
  const [ai, setAi] = useState(true);
  const [q, setQ] = useState("");
  const n = SLIDES.length;
  // 배너에서 물어본 대화: AI 도우미와 같은 대화를 쓰고, 여기서 시작한 부분만 배너에 보여 준다
  const chat = useChat();
  const [base, setBase] = useState<number | null>(null);
  const thread = base == null ? [] : chat.msgs.slice(base > chat.msgs.length ? 0 : base);
  const talking = base != null && (thread.length > 0 || chat.busy);
  const lastBot = [...thread].reverse().find((m) => m.from === "bot");
  const ask = (text: string) => {
    if (chat.busy) return;
    if (base == null || base > chat.msgs.length) setBase(chat.msgs.length);
    setI(0);
    setPaused(true);
    chat.send(text);
  };
  const follow = (lastBot?.items?.length ?? 0) >= 2
    ? ["첫 번째랑 두 번째 비교해줘", "1번 후기 어때?", "다른 거 더 보여줘"]
    : ["다른 거 더 보여줘", "지금 먹는 거랑 같이 먹어도 돼?"];
  const go = (d: number) => setI((v) => (v + d + n) % n);

  useEffect(() => {
    if (paused) return;
    if (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return;
    const t = setInterval(() => setI((v) => (v + 1) % n), 6000);
    return () => clearInterval(t);
  }, [paused, n]);

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    const text = q.trim();
    if (!text) return;
    if (ai) ask(text);
    else router.push(`/search?q=${encodeURIComponent(text)}`);
    setQ("");
  };

  const s = SLIDES[i];
  const tiles = Array.from({ length: 7 }, (_, k) => picks[k]);

  return (
    <section aria-roledescription="carousel" aria-label="메인 배너" className="relative" onFocusCapture={() => setPaused(true)}>
      <div
        className="relative min-h-[520px] overflow-hidden rounded-[28px] transition-colors duration-500"
        style={{ background: s.bg }}
        aria-roledescription="slide"
        aria-label={`${i + 1} / ${n}`}
      >
        <Leaf className="pointer-events-none absolute -bottom-12 -left-6 h-[260px] w-[260px]" color={s.leaf} />
        <Leaf className="pointer-events-none absolute -top-14 left-[42%] h-[220px] w-[220px] rotate-[160deg]" color={s.leaf} />

        {s.key === "brand" && (
          <div key="brand" className="motion-safe-anim animate-[oni-fade_.55s_ease-out]">
            <div className={`relative z-10 flex flex-col px-7 ${talking ? `gap-4 pb-16 pt-9 md:pl-[72px] md:pr-[64px] ${chat.busy || lastBot?.items?.length ? "xl:pr-[376px]" : ""}` : "max-w-[488px] gap-[18px] pb-20 pt-14 md:pl-[72px] md:pt-[64px]"}`}>
              <div className="flex flex-wrap items-center gap-1">
                <button
                  type="button"
                  role="switch"
                  aria-checked={ai}
                  onClick={() => setAi((v) => !v)}
                  className="flex items-center gap-2 self-start rounded-full border border-brand/40 bg-white py-1.5 pl-2.5 pr-3.5 text-[13.5px] font-bold text-brand-ink"
                >
                  <span className={`relative h-[14px] w-[26px] rounded-full transition-colors ${ai ? "bg-brand" : "bg-[#c9d2cd]"}`}>
                    <span className={`absolute top-[2px] h-[10px] w-[10px] rounded-full bg-white transition-all ${ai ? "left-[14px]" : "left-[2px]"}`} />
                  </span>
                  {ai ? "AI에게 물어보기" : "상품 검색"}
                </button>
                {talking && (
                  <span className="ml-auto flex items-center">
                    <button type="button" onClick={openAgent} className="rounded-full px-2 py-1.5 text-[13.5px] font-bold text-brand-ink">
                      창으로 보기
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        setBase(null);
                        setPaused(false);
                      }}
                      className="rounded-full px-2 py-1.5 text-[13.5px] text-muted underline-offset-2 hover:underline"
                    >
                      처음으로
                    </button>
                  </span>
                )}
              </div>
              {talking ? (
                <>
                  <Thread msgs={thread} busy={chat.busy} onExpand={openAgent} />
                  <Picks msg={lastBot} busy={chat.busy} compact />
                </>
              ) : (
              <>
              <h1 className="text-[34px] font-extrabold leading-[1.2] tracking-[-0.045em] text-ink-strong md:text-[50px]">
                근거 있는{" "}
                <span className="text-accent">영양제</span>,
                <br />
                나에게 맞게.
              </h1>
              <p className="text-[15.5px] leading-relaxed text-ink-2">
                실제 구매 리뷰와 성분·기능성 정보로 나에게 맞는{" "}
                <br className="hidden md:block" />
                영양제를 찾고, 맞지 않는 성분은 미리 걸러요.
              </p>
              </>
              )}
              <form onSubmit={submit} role="search" className="mt-1 flex items-center gap-2 rounded-2xl bg-white py-1.5 pl-5 pr-1.5 shadow-[0_14px_30px_-20px_rgba(20,50,35,.55)]">
                <label htmlFor="banner-q" className="sr-only">
                  {ai ? "AI 도우미에게 물어볼 내용" : "상품 검색어"}
                </label>
                <input
                  id="banner-q"
                  value={q}
                  onChange={(e) => setQ(e.target.value)}
                  placeholder={ai ? (talking ? "이어서 물어보세요" : "예) 요즘 눈이 건조해. 영양제 추천해줘") : "상품명, 브랜드, 성분"}
                  className="h-[52px] min-w-0 flex-1 bg-transparent text-[16.5px] outline-none placeholder:text-muted"
                />
                <button type="submit" className="h-[52px] rounded-xl bg-slate px-6 text-[16px] font-bold text-white hover:bg-slate-2">
                  찾기
                </button>
              </form>
              <div className="flex flex-wrap gap-1.5">
                {(talking ? follow : QUICK).map((t) => (
                  <button key={t} type="button" disabled={chat.busy} onClick={() => ask(t)} className="rounded-full bg-white/80 px-3.5 py-2 text-[14px] text-ink-2 hover:bg-white">
                    {t}
                  </button>
                ))}
              </div>
            </div>
            {talking ? <Picks msg={lastBot} busy={chat.busy} /> : <Tiles items={tiles} />}
            {!talking && (
            <div className="motion-safe-anim pointer-events-none absolute right-[340px] top-[86px] z-10 hidden animate-[oni-float_5s_ease-in-out_infinite] items-center gap-2 rounded-2xl bg-white px-3.5 py-2.5 shadow-[0_16px_32px_-18px_rgba(20,50,35,.6)] min-[1600px]:flex">
              <span className="grid h-7 w-7 place-items-center rounded-full bg-mint-2 text-brand"><CheckIcon size={15} strokeWidth={2.6} /></span>
              <span className="text-[13px] font-bold leading-tight text-ink-strong">
                성분 겹침 확인
                <span className="block text-[11.5px] font-medium text-muted">드시는 영양제와 비교해요</span>
              </span>
            </div>
            )}
          </div>
        )}

        {s.key === "safe" && (
          <div key="safe" className="motion-safe-anim relative z-10 grid min-h-[520px] animate-[oni-fade_.55s_ease-out] items-center gap-8 px-7 pb-20 pt-12 text-white md:grid-cols-[1fr_320px] md:px-[72px] md:py-0">
            <div className="flex flex-col gap-5">
              <span className="self-start rounded-full bg-white/10 px-3 py-1.5 text-[13.5px] font-bold text-[#9fd3b6] ring-1 ring-[#9fd3b6]/40">알레르기 · 임신 · 복용 중인 약까지</span>
              <h2 className="whitespace-nowrap text-[32px] font-extrabold leading-[1.22] tracking-[-0.045em] md:text-[40px]">
                피해야 할 성분은
                <br />
                <span className="text-[#ffa56b]">먼저 걸러</span> 드려요
              </h2>
              <p className="max-w-[380px] text-[15.5px] leading-relaxed text-white/75">건강 정보를 한 번 넣어 두면, 추천과 검색 결과에서 맞지 않는 성분이 든 상품을 알려 드려요.</p>
              <Link href={loggedIn ? "/signup" : "/login"} className="self-start rounded-xl bg-white px-5 py-3 text-[15.5px] font-bold text-slate hover:bg-mint">
                건강 정보 입력하기
              </Link>
            </div>
            <div className="hidden md:block" aria-hidden>
              <div className="rotate-[-2deg] rounded-[22px] bg-white p-5 text-ink-strong shadow-[0_30px_60px_-30px_rgba(0,0,0,.6)]">
                <div className="mb-3 flex items-center gap-2 text-[14px] font-extrabold">
                  <span className="grid h-7 w-7 place-items-center rounded-full bg-mint-2 text-brand"><ShieldIcon size={16} strokeWidth={2} /></span>
                  성분 확인 결과
                </div>
                {[
                  ["어유 오메가3", "생선 알레르기", "no"],
                  ["식물성(조류) 오메가3", "함께 드셔도 돼요", "ok"],
                  ["비타민 K2", "혈액 응고 약과 확인", "warn"],
                ].map(([n, t, k]) => (
                  <div key={n} className="flex items-center gap-3 border-t border-line py-3 first:border-t-0">
                    <span className={`grid h-8 w-8 flex-none place-items-center rounded-full ${k === "ok" ? "bg-mint-2 text-brand" : k === "no" ? "bg-[#fde4df] text-[#c2412d]" : "bg-warn-bg text-warn"}`}>
                      {k === "ok" ? <CheckIcon size={15} strokeWidth={2.6} /> : k === "no" ? <CloseIcon size={14} strokeWidth={2.6} /> : <span className="text-[15px] font-extrabold">!</span>}
                    </span>
                    <span className="flex-1">
                      <span className={`block text-[14.5px] font-bold ${k === "no" ? "text-muted line-through" : ""}`}>{n}</span>
                      <span className={`text-[12.5px] ${k === "ok" ? "text-brand-ink" : k === "no" ? "text-[#c2412d]" : "text-warn"}`}>{t}</span>
                    </span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}

        {s.key === "reorder" && (
          <div key="reorder" className="motion-safe-anim relative z-10 grid min-h-[520px] animate-[oni-fade_.55s_ease-out] items-center gap-8 px-7 pb-20 pt-12 text-ink-strong md:grid-cols-[1fr_320px] md:px-[72px] md:py-0">
            <div className="flex flex-col gap-5">
              <span className="self-start rounded-full border border-brand/50 bg-white/60 px-3 py-1.5 text-[13.5px] font-bold text-brand-ink">영양제함 재구매 알림</span>
              <h2 className="whitespace-nowrap text-[32px] font-extrabold leading-[1.22] tracking-[-0.045em] md:text-[40px]">
                다 드시기 전에
                <br />
                <span className="text-accent">미리</span> 알려 드려요
              </h2>
              <p className="max-w-[380px] text-[15.5px] leading-relaxed text-ink-2">구매일과 하루 섭취량으로 남은 양을 계산해, 떨어지기 전에 다시 구매할 수 있게 알려 드려요.</p>
              <Link href="/cabinet" className="self-start rounded-xl bg-slate px-5 py-3 text-[15.5px] font-bold text-white hover:bg-slate-2">
                영양제함 채우기
              </Link>
            </div>
            <div className="relative hidden h-[300px] md:block" aria-hidden>
              <div className="absolute inset-x-6 top-0 rounded-[20px] bg-white/70 p-4 text-[13px] text-ink-2">
                <div className="flex items-center gap-2"><span className="h-6 w-6 rounded-lg bg-mint-2" /><b className="text-ink-strong">비타민 D</b><span className="ml-auto">약 46일분</span></div>
              </div>
              <div className="absolute inset-x-0 top-[38px] rotate-[1.5deg] rounded-[22px] bg-white p-5 shadow-[0_30px_60px_-30px_rgba(30,50,40,.45)]">
                <div className="flex items-center gap-2 text-[12.5px] text-muted">
                  <span className="grid h-7 w-7 place-items-center rounded-full bg-brand text-white"><BellIcon size={15} strokeWidth={2} /></span>
                  <b className="text-ink-strong">oni</b> · 재구매 알림
                </div>
                <p className="mt-3 text-[17px] font-extrabold leading-snug text-ink-strong">칼슘 마그네슘, 약 5일분 남았어요</p>
                <div className="mt-3 h-2 overflow-hidden rounded-full bg-mint-2"><div className="h-full w-[14%] rounded-full bg-accent" /></div>
                <div className="mt-1.5 flex justify-between text-[12px] text-muted"><span>하루 2정</span><span>D-5</span></div>
                <div className="mt-4 flex gap-2">
                  <span className="flex h-10 flex-1 items-center justify-center rounded-xl border border-line-2 text-[13.5px] font-semibold">나중에</span>
                  <span className="flex h-10 flex-1 items-center justify-center rounded-xl bg-slate text-[13.5px] font-bold text-white">바로 재구매</span>
                </div>
              </div>
            </div>
          </div>
        )}

        <div className="absolute bottom-6 left-7 z-10 flex gap-1.5 md:left-[72px]" aria-hidden>
          {SLIDES.map((x, k) => (
            <span key={x.key} className={`h-1.5 rounded-full transition-all ${k === i ? "w-6 bg-brand" : "w-1.5 bg-black/15"} ${s.key === "safe" && k === i ? "!bg-white" : ""}`} />
          ))}
        </div>
        <div className="absolute bottom-5 right-5 z-10 flex h-[34px] items-center gap-1 rounded-full bg-black/45 pl-3.5 pr-1 text-[13.5px] text-white">
          <span>
            <b>{i + 1}</b> / {n}
          </span>
          <button type="button" aria-label={paused ? "자동 넘김 다시 시작" : "자동 넘김 일시정지"} onClick={() => setPaused((v) => !v)} className="grid h-7 w-7 place-items-center">
            {paused ? <PlayIcon /> : <PauseIcon />}
          </button>
        </div>
      </div>

      <button
        type="button"
        aria-label="이전 배너"
        onClick={() => go(-1)}
        className="absolute left-3 top-1/2 z-20 hidden h-10 w-10 -translate-y-1/2 place-items-center rounded-full bg-white/85 text-ink-strong shadow-[0_4px_14px_-6px_rgba(0,0,0,.3)] hover:bg-white md:grid"
      >
        <ChevronLeft size={20} />
      </button>
      <button
        type="button"
        aria-label="다음 배너"
        onClick={() => go(1)}
        className="absolute right-3 top-1/2 z-20 hidden h-10 w-10 -translate-y-1/2 place-items-center rounded-full bg-white/85 text-ink-strong shadow-[0_4px_14px_-6px_rgba(0,0,0,.3)] hover:bg-white md:grid"
      >
        <ChevronRight size={20} />
      </button>
    </section>
  );
}
