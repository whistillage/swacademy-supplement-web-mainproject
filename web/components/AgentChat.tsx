"use client";

import Link from "next/link";
import { Thumb } from "./ProductCard";
import { useEffect, useRef, useState } from "react";
import { useChat } from "@/lib/chat";
import { getRecent, RECENT_EVENT } from "@/lib/recent";
import { useStore } from "@/lib/store";
import { ChatIcon, ChevronDown, SendIcon } from "./Icons";

export default function AgentChat({
  viewing,
  variant,
  onCollapse,
  pending,
  onPendingDone,
  dragHandle,
  bodyHeight,
  onResizeStart,
}: {
  viewing?: string;
  variant: "card" | "panel";
  onCollapse?: () => void;
  pending?: string | null;
  onPendingDone?: () => void;
  /** 떠 있는 대화창: 윗부분을 잡고 끌어 옮기기 (AgentDock) */
  dragHandle?: { onPointerDown: (e: React.PointerEvent) => void; onDoubleClick: () => void };
  /** 떠 있는 대화창: 대화 칸 높이 (CSS 값, AgentDock 이 정한다) */
  bodyHeight?: string;
  /** 떠 있는 대화창: 위·왼쪽 가장자리를 잡고 늘리기 */
  onResizeStart?: (e: React.PointerEvent, edge: "top" | "left" | "corner") => void;
}) {
  const { profile, cabinet, me } = useStore();
  const who = me?.id ?? "guest";
  // 방금 전에 본 상품 (지금 보는 상품 말고): "방금 본 상품이랑 비교" 바로가기
  const [prev, setPrev] = useState<string | null>(null);
  useEffect(() => {
    const read = () => setPrev(getRecent(who).find((x) => x !== viewing) ?? null);
    read();
    window.addEventListener(RECENT_EVENT, read);
    return () => window.removeEventListener(RECENT_EVENT, read);
  }, [who, viewing]);
  const first = cabinet[0]?.item.main?.name;
  const greeting = viewing
    ? "이 상품에 대해 궁금한 점을 물어보세요. 드시는 영양제와 겹치는지, 같이 먹어도 되는지 알려 드릴게요."
    : first
      ? `안녕하세요${profile.name ? `, ${profile.name}님` : ""}. ${first} 드시고 계시네요. 요즘 신경 쓰이는 점을 말씀해 주시면 함께 먹기 좋은 영양제를 찾아 드릴게요.`
      : "안녕하세요. 요즘 신경 쓰이는 점을 말씀해 주시면 맞는 성분과 영양제를 찾아 드릴게요.";
  const chat = useChat();
  const { busy } = chat;
  const msgs = [{ from: "bot" as const, text: greeting }, ...chat.msgs];   // 인사는 저장하지 않는다
  const [text, setText] = useState("");
  const end = useRef<HTMLDivElement>(null);

  useEffect(() => {
    end.current?.scrollIntoView({ block: "nearest" });
  }, [chat.msgs.length, busy]);

  const send = (message: string) => {
    setText("");
    chat.send(message, viewing);
  };

  useEffect(() => {
    if (pending) {
      send(pending);
      onPendingDone?.();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pending]);

  const lastItems = [...chat.msgs].reverse().find((m) => m.from === "bot" && (m.items?.length ?? 0) >= 2);
  const lastOne = [...chat.msgs].reverse().find((m) => m.from === "bot" && (m.items?.length ?? 0) >= 1);
  const suggestions = lastItems
    ? ["첫 번째랑 두 번째 비교해줘", "1번 후기 어때?", "1번 영양제함에 추가해", "다른 거 더 보여줘"]
    : viewing
      ? [...(prev ? ["방금 본 상품이랑 뭐가 달라?"] : []), "이거 먹은 사람들 후기 어때?", "지금 먹는 거랑 같이 먹어도 돼?", "장바구니에 담아줘"]
      : lastOne
        ? ["후기 어때?", "영양제함에 추가해", "다른 거 더 보여줘"]
        : ["눈이 건조해", "잠을 자주 깨", "내 영양제 다 같이 먹어도 돼?"];

  return (
    <section
      aria-label="AI 영양 도우미"
      className={`relative flex flex-col overflow-hidden rounded-[20px] border border-[#e6eae8] bg-white ${variant === "card" ? "shadow-[0_12px_40px_rgba(18,32,26,.16)]" : ""}`}
    >
      {onResizeStart && (
        <>
          {/* 카톡처럼 위·왼쪽 가장자리를 잡고 끌어서 창 늘리기 (두 번 누르면 기본 크기) */}
          <span data-nodrag aria-hidden onPointerDown={(e) => onResizeStart(e, "top")} className="group absolute inset-x-6 top-0 z-10 h-2 cursor-ns-resize">
            <span className="mx-auto mt-[3px] block h-1 w-10 rounded-full bg-line-2 opacity-0 transition-opacity group-hover:opacity-100" />
          </span>
          <span data-nodrag aria-hidden onPointerDown={(e) => onResizeStart(e, "left")} className="absolute inset-y-6 left-0 z-10 w-2 cursor-ew-resize" />
          <span data-nodrag aria-hidden onPointerDown={(e) => onResizeStart(e, "corner")} className="absolute left-0 top-0 z-20 h-4 w-4 cursor-nwse-resize" />
        </>
      )}
      <div
        className={`flex items-center gap-2.5 border-b border-[#f0f2f1] px-4 py-3 ${dragHandle ? "cursor-grab touch-none select-none active:cursor-grabbing" : ""}`}
        title={dragHandle ? "끌어서 옮길 수 있어요 (두 번 누르면 원래 자리)" : undefined}
        {...dragHandle}
      >
        <span className="grid h-7 w-7 place-items-center rounded-full bg-brand text-white">
          <ChatIcon size={16} />
        </span>
        <div className="flex flex-1 flex-col">
          <b className="text-[15px]">AI 영양 도우미</b>
          {viewing && <span className="text-xs text-muted">이 상품에 대해 물어보세요</span>}
        </div>
        {chat.msgs.length > 0 && (
          <button type="button" data-nodrag onClick={chat.reset} className="min-h-11 px-2 text-[13px] text-muted underline">
            새 대화
          </button>
        )}
        {onCollapse && (
          <button type="button" data-nodrag aria-label="접기" onClick={onCollapse} className="grid h-11 w-11 place-items-center text-muted">
            <ChevronDown />
          </button>
        )}
      </div>
      <div
        className={`flex flex-col gap-3 overflow-y-auto p-4 leading-relaxed ${variant === "card" ? "text-[15.5px]" : "max-h-[520px] text-sm"}`}
        style={bodyHeight ? { height: bodyHeight } : undefined}
      >
        {msgs.map((m, i) =>
          m.from === "me" ? (
            <p key={i} className="max-w-[80%] self-end rounded-[14px_14px_4px_14px] bg-brand px-3 py-2.5 text-white">
              {m.text}
            </p>
          ) : (
            <div key={i} className="flex max-w-[92%] flex-col gap-2 self-start">
              <p className="rounded-[14px_14px_14px_4px] bg-soft px-3 py-2.5">{m.text}</p>
              {m.table && m.table.rows.length > 0 && (
                <div className="max-w-full overflow-x-auto rounded-xl border border-line">
                  <table className="min-w-full text-left text-xs">
                    <thead className="bg-panel text-muted">
                      <tr>
                        {m.table.columns.map((c, j) => (
                          <th key={j} className="whitespace-nowrap px-2 py-1.5 font-bold">{c}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {m.table.rows.map((row, r) => (
                        <tr key={r} className="border-t border-line align-top">
                          {row.map((v, j) => (
                            <td key={j} className={`px-2 py-1.5 ${j === 0 ? "whitespace-nowrap font-bold" : "min-w-[90px]"} ${/^(\d{3,}|1\d\d)%$/.test(v) ? "font-bold text-warn" : ""}`}>
                              {v}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
              {m.summary && m.items?.length ? (
                <p className="text-[13px] font-bold text-brand-ink">💡 {m.summary}</p>
              ) : null}
              {m.items?.map((r, n) => (
                <Link
                  key={r.item.id}
                  href={`/products/${r.item.id}`}
                  className={`flex gap-2 rounded-xl border border-line px-2.5 py-2 hover:border-[#b9d9cb] ${r.reason ? "items-start" : "items-center"}`}
                >
                  <span className="relative flex-none">
                    <Thumb size={variant === "card" ? 60 : 44} src={r.item.image} />
                    <span className="absolute -left-1.5 -top-1.5 grid h-5 min-w-5 place-items-center rounded-full bg-brand px-1 text-[11px] font-bold text-white">
                      {n + 1}
                    </span>
                  </span>
                  <span className="flex min-w-0 flex-col">
                    <span className={`font-medium ${variant === "card" ? "line-clamp-2 text-[14.5px] leading-snug" : "truncate text-[13px]"}`}>{r.item.name}</span>
                    {r.reason ? (
                      <>
                        {/* SPiKE 의 추천 이유가 첫 줄 (받은 그대로), 사이트의 주의 문구는 그 아래 */}
                        <span className={`mt-1 rounded-md bg-mint-2 leading-snug text-brand-ink ${variant === "card" ? "px-2 py-1.5 text-[13.5px]" : "px-1.5 py-1 text-xs"}`}>{r.reason}</span>
                        {r.notes.filter((x) => x.kind === "caution").map((x) => (
                          <span key={x.text} className="mt-0.5 text-[11px] leading-snug text-warn">⚠ {x.text}</span>
                        ))}
                      </>
                    ) : (
                      <span className="truncate text-xs text-brand-ink">
                        {r.notes.find((n) => n.kind === "reason")?.text ?? r.item.main?.name}
                      </span>
                    )}
                  </span>
                </Link>
              ))}
            </div>
          ),
        )}
        {busy && <p className="self-start rounded-[14px] bg-soft px-3 py-2.5 text-muted">찾는 중…</p>}
        {!busy && (msgs.length === 1 || chat.msgs[chat.msgs.length - 1]?.from === "bot") && (
          <div className="flex flex-wrap gap-1.5">
            {suggestions.map((s) => (
              <button
                key={s}
                type="button"
                onClick={() => send(s)}
                className="min-h-9 rounded-full border border-mint-line px-3 text-[13px] font-medium text-brand-ink"
              >
                {s}
              </button>
            ))}
          </div>
        )}
        <div ref={end} />
      </div>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          send(text);
        }}
        className="flex gap-2 border-t border-[#f0f2f1] p-3"
      >
        <label className="flex-1">
          <span className="sr-only">메시지</span>
          <input
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder="무엇이든 물어보세요"
            className="h-11 w-full rounded-xl border border-line-2 px-3 text-sm outline-none focus:border-brand"
          />
        </label>
        <button type="submit" aria-label="보내기" disabled={busy} className="grid h-11 w-11 place-items-center rounded-xl bg-brand text-white">
          <SendIcon />
        </button>
      </form>
    </section>
  );
}
