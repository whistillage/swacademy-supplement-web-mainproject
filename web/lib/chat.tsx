"use client";

import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { api } from "./api";
import { getRecent } from "./recent";
import { useStore } from "./store";
import type { ChatTable, ChatTurn, Rec } from "./types";

/**
 * AI 도우미 대화. 화면을 옮겨도 이어지도록 앱 전체에 하나만 두고, 이 브라우저에 저장한다 (회원마다 따로).
 * 질문할 때 이전 대화(보여 준 상품 ID 포함)를 서버에 같이 보내서 "아까 첫 번째랑 두 번째 차이"를 알아듣게 한다.
 */
export type ChatMsg = { from: "bot" | "me"; text: string; items?: Rec[]; goals?: string[]; viewing?: string; table?: ChatTable | null; summary?: string | null };

const MAX = 40;
const key = (who: string) => `supplement-web:chat:${who}`;

function load(who: string): ChatMsg[] {
  try {
    const v = localStorage.getItem(key(who));
    return v ? (JSON.parse(v) as ChatMsg[]) : [];
  } catch {
    return [];
  }
}

function useChatState() {
  const store = useStore();
  const { me, ready, profile } = store;
  const who = me?.id ?? "guest";
  const [msgs, setMsgs] = useState<ChatMsg[]>([]);
  const [busy, setBusy] = useState(false);
  const loaded = useRef<string | null>(null);

  useEffect(() => {
    if (!ready) return;
    setMsgs(load(who));
    loaded.current = who;
  }, [ready, who]);

  useEffect(() => {
    if (loaded.current !== who) return;          // 다른 회원의 대화를 덮어쓰지 않게
    try {
      localStorage.setItem(key(who), JSON.stringify(msgs.slice(-MAX)));
    } catch {
      /* storage blocked: 이 화면에서만 기억 */
    }
  }, [msgs, who]);

  const send = useCallback(
    async (message: string, viewing?: string) => {
      const m = message.trim();
      if (!m || busy) return;
      const history: ChatTurn[] = msgs.slice(-12).map((x) => ({
        role: x.from,
        text: x.text,
        items: (x.items ?? []).map((r) => r.item.id),
        goals: x.goals ?? [],
      }));
      setMsgs((x) => [...x, { from: "me", text: m, viewing }]);
      setBusy(true);
      try {
        // 최근 본 상품 (지금 보는 상품 빼고, 최신순): "방금 전 상품" 같은 말을 알아듣게
        const recent = getRecent(who).filter((x) => x !== viewing);
        const r = await api.chat(profile, m, viewing, history, recent);
        setMsgs((x) => [...x, { from: "bot", text: r.reply, items: r.items.slice(0, 4), goals: r.goals, table: r.table ?? null, summary: r.reason_summary ?? null }]);
        if (r.actions?.length) await store.reload();     // 도우미가 영양제함·장바구니·관심에 넣었다
      } catch {
        setMsgs((x) => [...x, { from: "bot", text: "추천 서버에 연결하지 못했어요. 잠시 뒤 다시 시도해 주세요." }]);
      } finally {
        setBusy(false);
      }
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [busy, msgs, profile, who],
  );

  const reset = useCallback(() => setMsgs([]), []);

  return { msgs, busy, send, reset };
}

const Ctx = createContext<ReturnType<typeof useChatState> | null>(null);

export function ChatProvider({ children }: { children: React.ReactNode }) {
  return <Ctx.Provider value={useChatState()}>{children}</Ctx.Provider>;
}

export function useChat() {
  const c = useContext(Ctx);
  if (!c) throw new Error("ChatProvider missing");
  return c;
}

/** 탈퇴할 때 이 회원의 대화 기록도 지운다. */
export function forgetChat(userId: string) {
  try {
    localStorage.removeItem(key(userId));
  } catch {
    /* ignore */
  }
}
