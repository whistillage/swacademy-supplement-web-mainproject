"use client";

import { usePathname } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import AgentChat from "./AgentChat";
import { ChatIcon } from "./Icons";

const EVENT = "agent:ask";
const POS_KEY = "supplement-web:agent-dock";   // 끌어다 놓은 위치 (화면 오른쪽·아래에서 떨어진 거리, px)
const MARGIN = 8;
const SIZE_KEY = "supplement-web:agent-size-2"; // 끌어서 바꾼 대화창 크기 (기본 크기를 키우면서 새 이름으로)
const BASE = { w: 480, h: 660 };                // 기본 크기: 너비, 대화 칸 높이
const MIN = { w: 360, h: 320 };                 // 끌어서 줄일 수 있는 가장 작은 크기
const ROOM = 190;                               // 낮은 화면에서 대화 칸 말고 남겨 둘 높이 (머리·입력칸·화면 여백)
const ROOM_PHONE = 240;                         // 휴대폰: 아래 탭 줄만큼 더 (아래 md: 와 같은 768px 기준)

type Size = { w: number; h: number };
function loadSize(): Size | null {
  try {
    const v = JSON.parse(localStorage.getItem(SIZE_KEY) ?? "null");
    return v && typeof v.w === "number" && typeof v.h === "number" ? v : null;
  } catch {
    return null;
  }
}
function saveSize(s: Size | null) {
  try {
    if (s) localStorage.setItem(SIZE_KEY, JSON.stringify(s));
    else localStorage.removeItem(SIZE_KEY);
  } catch {
    /* ignore */
  }
}

type Pos = { r: number; b: number };

function loadPos(): Pos | null {
  try {
    const v = JSON.parse(localStorage.getItem(POS_KEY) ?? "null");
    return v && typeof v.r === "number" && typeof v.b === "number" ? v : null;
  } catch {
    return null;
  }
}

function savePos(p: Pos | null) {
  try {
    if (p) localStorage.setItem(POS_KEY, JSON.stringify(p));
    else localStorage.removeItem(POS_KEY);
  } catch {
    /* 저장이 막힌 브라우저: 이번 화면에서만 */
  }
}

const OPEN = "agent:open";
/** 질문 없이 대화창만 펼치기 (배너에서 '크게 보기') */
export function openAgent() {
  window.dispatchEvent(new Event(OPEN));
}

/** 어디서든 AI 도우미에게 질문 보내기 (홈 검색창의 'AI에게 묻기'). */
export function askAgent(text: string) {
  window.dispatchEvent(new CustomEvent(EVENT, { detail: text }));
}

/**
 * 모든 화면에 붙는 AI 도우미. 홈은 펼친 카드, 다른 화면은 버튼, 상품 상세는 페이지 안 패널을 쓴다.
 * 버튼이나 대화창 윗부분을 잡고 끌면 화면 어디로든 옮길 수 있고, 위치는 이 브라우저에 기억한다 (두 번 누르면 원래 자리).
 */
export default function AgentDock() {
  const path = usePathname();
  const onDetail = path.startsWith("/products/");
  const [open, setOpen] = useState(false);
  const [pending, setPending] = useState<string | null>(null);
  const [pos, setPos] = useState<Pos | null>(null);
  const box = useRef<HTMLDivElement>(null);
  const dragged = useRef(false);                     // 끌었으면 손을 뗄 때 버튼 '누름'으로 치지 않는다

  const [size, setSize] = useState<Size | null>(null);
  useEffect(() => {
    setPos(loadPos());
    setSize(loadSize());
  }, []);

  /** 위·왼쪽 가장자리를 끌어 늘리기. 오른쪽·아래는 화면에 붙어 있어 위·왼쪽으로 커진다. MIN 보다 작아지지는 않는다. */
  const startResize = (e: React.PointerEvent, edge: "top" | "left" | "corner") => {
    if (e.button !== 0) return;
    e.preventDefault();
    e.stopPropagation();
    const el = box.current;
    if (!el) return;
    const rect = el.getBoundingClientRect();
    const want = size ?? BASE;
    const cur = { w: Math.min(want.w, window.innerWidth - 32), h: Math.min(want.h, window.innerHeight - (window.innerWidth < 768 ? ROOM_PHONE : ROOM)) };   // 지금 보이는 크기
    const start = { x: e.clientX, y: e.clientY, w: cur.w, h: cur.h };
    const chrome = rect.height - cur.h;              // 머리·입력칸 높이
    const maxH = Math.max(MIN.h, rect.bottom - MARGIN - chrome);
    const maxW = Math.max(MIN.w, Math.min(860, rect.right - MARGIN));
    let last = cur;
    const move = (ev: PointerEvent) => {
      const w = edge === "top" ? start.w : Math.min(maxW, Math.max(MIN.w, start.w + (start.x - ev.clientX)));
      const h = edge === "left" ? start.h : Math.min(maxH, Math.max(MIN.h, start.h + (start.y - ev.clientY)));
      last = { w, h };
      setSize(last);
    };
    const up = () => {
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerup", up);
      if (last !== cur) saveSize(last);
    };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up);
  };

  /** 화면 밖으로 나가지 않게 */
  const clamp = useCallback((p: Pos): Pos => {
    const el = box.current;
    const w = el?.offsetWidth ?? 160, h = el?.offsetHeight ?? 56;
    return {
      r: Math.min(Math.max(MARGIN, p.r), Math.max(MARGIN, window.innerWidth - w - MARGIN)),
      b: Math.min(Math.max(MARGIN, p.b), Math.max(MARGIN, window.innerHeight - h - MARGIN)),
    };
  }, []);

  useEffect(() => {
    const fit = () => setPos((p) => (p ? clamp(p) : p));
    window.addEventListener("resize", fit);
    fit();
    return () => window.removeEventListener("resize", fit);
  }, [clamp, open]);

  const startDrag = (e: React.PointerEvent) => {
    if (e.button !== 0 || (e.target as HTMLElement).closest("[data-nodrag]")) return;
    const el = box.current;
    if (!el) return;
    const rect = el.getBoundingClientRect();
    const start = { x: e.clientX, y: e.clientY, r: window.innerWidth - rect.right, b: window.innerHeight - rect.bottom };
    dragged.current = false;
    const move = (ev: PointerEvent) => {
      const dx = ev.clientX - start.x, dy = ev.clientY - start.y;
      if (!dragged.current && Math.hypot(dx, dy) < 5) return;
      dragged.current = true;
      setPos(clamp({ r: start.r - dx, b: start.b - dy }));
    };
    const up = () => {
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerup", up);
      if (dragged.current) setPos((p) => (savePos(p), p));
    };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up);
  };

  const resetPos = () => {
    savePos(null);
    setPos(null);
    saveSize(null);
    setSize(null);
  };

  // 화면을 옮기면 접어 둔다 (홈에서도 펼쳐 두면 배너·카드를 가려서 닫힌 버튼으로 시작)
  useEffect(() => {
    setOpen(false);
  }, [path]);

  useEffect(() => {
    const on = (e: Event) => {
      setOpen(true);
      setPending((e as CustomEvent<string>).detail);
    };
    const show = () => setOpen(true);
    window.addEventListener(EVENT, on);
    window.addEventListener(OPEN, show);
    return () => {
      window.removeEventListener(EVENT, on);
      window.removeEventListener(OPEN, show);
    };
  }, []);

  if (onDetail || path.startsWith("/login") || path.startsWith("/signup") || path.startsWith("/pay/")) return null;

  return (
    <div
      ref={box}
      className={`fixed z-40 ${pos ? "" : "bottom-[72px] right-4 md:bottom-6 md:right-6"}`}
      style={pos ? { right: pos.r, bottom: pos.b } : undefined}
    >
      {open ? (
        <div className="[--room:240px] md:[--room:190px]" style={{ width: `min(${(size ?? BASE).w}px, calc(100vw - 32px))` }}>
          <AgentChat
            bodyHeight={`min(${(size ?? BASE).h}px, calc(100dvh - var(--room)))`}
            onResizeStart={startResize}
            variant="card"
            onCollapse={() => setOpen(false)}
            pending={pending}
            onPendingDone={() => setPending(null)}
            dragHandle={{ onPointerDown: startDrag, onDoubleClick: resetPos }}
          />
        </div>
      ) : (
        <button
          type="button"
          onPointerDown={startDrag}
          onDoubleClick={resetPos}
          onClick={() => {
            if (dragged.current) {
              dragged.current = false;
              return;
            }
            setOpen(true);
          }}
          title="누르면 열리고, 끌면 옮겨져요 (두 번 누르면 원래 자리)"
          className="flex h-14 cursor-grab touch-none items-center gap-2 rounded-full bg-brand pl-4 pr-5 text-[15px] font-bold text-white shadow-[0_8px_24px_rgba(14,122,85,.3)] active:cursor-grabbing"
        >
          <ChatIcon />
          AI 도우미
        </button>
      )}
    </div>
  );
}
