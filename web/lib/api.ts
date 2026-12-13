import type { AdminOverview, AdminRows, Facets, ItemFilter, PaymentsConfig, ReviewDigest, ReviewSort } from "./types";
import type { Address, CabinetOut, CartOut, ChatReply, ChatTurn, DemoAccount, Item, Me, MyReview, Note, Option, Order, Pregnancy, Profile, Rec, Review, ReviewSummary, Reviewable, SignupBody, SignupTicket, SocialProvider, TokenOut } from "./types";

export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
const TOKEN_KEY = "supplement-web:token";

export const token = {
  get: () => {
    try {
      return localStorage.getItem(TOKEN_KEY);
    } catch {
      return null;
    }
  },
  set: (t: string | null) => {
    try {
      if (t) localStorage.setItem(TOKEN_KEY, t);
      else localStorage.removeItem(TOKEN_KEY);
    } catch {
      /* storage blocked: stays logged in for this page only */
    }
  },
};

/**
 * 간편로그인으로 처음 온 사람의 가입 대기표 (회원 아님, 서버에서 30분 유효). 이 탭에만 둔다.
 * link: "이미 가입했어요"를 골라 기존 계정에 로그인하는 중이면 true → 로그인되면 그 계정에 연결한다.
 */
export type PendingSignup = { ticket: string; provider: SocialProvider; next: string; link?: boolean };
const SIGNUP_KEY = "supplement-web:signup";

export const pendingSignup = {
  get: (): PendingSignup | null => {
    try {
      const v = sessionStorage.getItem(SIGNUP_KEY);
      return v ? (JSON.parse(v) as PendingSignup) : null;
    } catch {
      return null;
    }
  },
  set: (v: PendingSignup | null) => {
    try {
      if (v) sessionStorage.setItem(SIGNUP_KEY, JSON.stringify(v));
      else sessionStorage.removeItem(SIGNUP_KEY);
    } catch {
      /* storage blocked */
    }
  },
};

/**
 * 우리 서비스에서 로그아웃하면 표시해 두고, 다음 간편로그인 한 번은 카카오·네이버·구글 계정을 다시 확인하게 한다.
 * 로그인에 성공하면 지운다. (이 브라우저에만 저장)
 */
const REAUTH_KEY = "supplement-web:reauth";
export const reauth = {
  need: () => {
    try {
      return localStorage.getItem(REAUTH_KEY) === "1";
    } catch {
      return false;
    }
  },
  set: (on: boolean) => {
    try {
      if (on) localStorage.setItem(REAUTH_KEY, "1");
      else localStorage.removeItem(REAUTH_KEY);
    } catch {
      /* storage blocked */
    }
  },
};

/** 간편로그인 시작 주소. 로그아웃 직후면 계정 다시 확인. */
export const socialStartUrl = (provider: string, next: string) =>
  `${API_URL}/auth/${provider}/start?next=${encodeURIComponent(next)}${reauth.need() ? "&reauth=true" : ""}`;

export const PROVIDER_KO: Record<SocialProvider, string> = { kakao: "카카오", naver: "네이버", google: "구글" };

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const t = typeof window !== "undefined" ? token.get() : null;
  const res = await fetch(`${API_URL}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...(t ? { Authorization: `Bearer ${t}` } : {}), ...(init?.headers ?? {}) },
    cache: "no-store",
  });
  if (!res.ok) {
    let msg = `${res.status}`;
    try {
      const body = await res.json();
      msg = typeof body.detail === "string" ? body.detail : msg;
    } catch {
      /* not json */
    }
    throw new ApiError(res.status, msg);
  }
  return res.status === 204 ? (undefined as T) : res.json();
}

/** 빈 값은 빼고 쿼리 문자열로 */
const qs = (o: Record<string, string | number | undefined | null>) =>
  new URLSearchParams(Object.entries(o).filter(([, v]) => v !== undefined && v !== null && v !== "").map(([k, v]) => [k, String(v)])).toString();

const send = <T>(method: string, path: string, body?: unknown) =>
  call<T>(path, { method, body: body === undefined ? undefined : JSON.stringify(body) });

export const api = {
  // 상품·추천 (로그인했으면 서버가 DB 프로필을 쓴다; profile 은 둘러보기용)
  meta: () =>
    call<{ goals: Option[]; allergens: Option[]; demo?: boolean; demo_accounts?: DemoAccount[]; usd_krw?: number; payments?: PaymentsConfig }>("/meta"),
  search: (q: string, limit = 20) => call<Item[]>(`/items?q=${encodeURIComponent(q)}&limit=${limit}`),
  /** 상품 목록: 성분 ID·대상으로 거르고 전체를 sort 로 정렬한 뒤 offset 부터 limit 개 */
  items: (f: ItemFilter, offset = 0, limit = 20) => call<Item[]>(`/items?${qs({ ...f, offset, limit })}`),
  facets: () => call<Facets>("/items/facets"),
  item: (id: string) => call<{ item: Item; cautions: string[] }>(`/items/${id}`),
  itemContext: (id: string, profile: Profile) =>
    send<{ notes: Note[]; pairs: Rec[]; source: "spike" | "fallback" }>("POST", `/items/${id}/context`, { profile, limit: 4 }),
  ranking: (limit = 6, f: { ingredient?: string; target?: string } = {}, offset = 0) =>
    call<Rec[]>(`/ranking?${qs({ ...f, limit, offset })}`),
  recommend: (profile: Profile, opts: { goals?: string[]; extra_owned?: string[]; limit?: number } = {}) =>
    send<{ source: "model" | "similar" | "popular" | "fallback"; items: Rec[] }>("POST", "/recommend", { profile, ...opts }),
  cartCheck: (profile: Profile, items: string[]) =>
    send<{ notes: Record<string, Note[]>; adds: Rec[]; source: string }>("POST", "/cart/check", { profile, items }),
  wishlist: (profile: Profile, items: string[]) =>
    send<{ comments: Record<string, Note[]>; similar: Rec[]; source: string }>("POST", "/wishlist/comments", { profile, items }),
  chat: (profile: Profile, message: string, viewing?: string, history: ChatTurn[] = [], recent: string[] = []) =>
    send<ChatReply>("POST", "/agent/chat", { profile, message, viewing, history, recent }),

  // 리뷰
  reviews: (id: string, offset = 0, limit = 20, sort: ReviewSort = "recent") =>
    call<Review[]>(`/items/${id}/reviews?offset=${offset}&limit=${limit}&sort=${sort}`),
  reviewSummary: (id: string) => call<ReviewSummary>(`/items/${id}/reviews/summary`),
  reviewDigest: (id: string) => call<ReviewDigest>(`/items/${id}/reviews/aspects`),
  addReview: (id: string, r: { rating: number; text: string }) => send<Review>("POST", `/items/${id}/reviews`, r),
  editReview: (id: string, rid: string, r: { rating: number; text: string }) =>
    send<Review>("PUT", `/items/${id}/reviews/${rid}`, r),
  deleteReview: (id: string, rid: string) => send<void>("DELETE", `/items/${id}/reviews/${rid}`),
  reviewStatus: (id: string) =>
    call<{ can_write: boolean; reason: "login" | "not_delivered" | "already" | "ok" }>(`/items/${id}/review-status`),

  // 결제 (KG이니시스)
  payPrepare: (b: { address: Address; memo: string | null; save_address: boolean; add_to_cabinet: boolean }) =>
    send<{ order_id: string; payment_id: string; amount: number; js_url: string; fields: Record<string, string>; mode?: "layer" | "redirect"; action?: string | null }>(
      "POST",
      "/payments/inicis/prepare",
      b,
    ),
  refundNow: (paymentId: string) => send<{ status: string }>("POST", `/payments/${paymentId}/refund`),

  // (개발용) 데이터·DB 보기
  adminOverview: () => call<AdminOverview>("/admin/overview"),
  adminRows: (db: string, table: string, offset = 0, limit = 50, q = "") =>
    call<AdminRows>(`/admin/db/${db}/${encodeURIComponent(table)}?offset=${offset}&limit=${limit}&q=${encodeURIComponent(q)}`),

  // 로그인
  demoLogin: (n: number) => send<TokenOut>("POST", `/auth/demo/${n}`),
  signup: (b: SignupBody) => send<TokenOut>("POST", "/auth/signup", b),
  signupTicket: (t: string) => call<SignupTicket>(`/auth/signup/${encodeURIComponent(t)}`),
  cancelSignup: (t: string) => send<void>("DELETE", `/auth/signup/${encodeURIComponent(t)}`),
  link: (ticket: string) => send<Me>("POST", "/auth/link", { ticket }),
  nicknameCheck: (nickname: string) =>
    call<{ ok: boolean; reason: string | null }>(`/auth/nickname-check?nickname=${encodeURIComponent(nickname)}`),
  emailLogin: (email: string, password: string) => send<TokenOut>("POST", "/auth/email/login", { email, password }),
  devSocial: (provider: string, body: { provider_user_id: string; name?: string; model_user_id?: string; email?: string; sex?: string; birth?: string }) =>
    send<TokenOut>("POST", `/auth/dev/${provider}`, body),
  logout: () => send<void>("POST", "/auth/logout"),

  // 회원 (/me)
  me: () => call<Me>("/me"),
  updateMe: (b: { name?: string | null; nickname?: string | null; email?: string | null; sex?: "female" | "male" | null; birth_date?: string | null }) => send<Me>("PATCH", "/me", b),
  putHealth: (b: { consent: boolean; allergens?: string[]; pregnancy?: Pregnancy; vegan?: boolean; on_medication?: boolean }) =>
    send<Me>("PUT", "/me/health", b),
  putGoals: (goals: string[]) => send<Me>("PUT", "/me/goals", { goals }),
  withdraw: () => send<void>("DELETE", "/me"),
  cabinet: () => call<CabinetOut[]>("/me/cabinet"),
  putCabinet: (id: string, b: { days_per_pack?: number | null; reorder_alert?: boolean } = {}) =>
    send<CabinetOut>("PUT", `/me/cabinet/${id}`, b),
  deleteCabinet: (id: string) => send<void>("DELETE", `/me/cabinet/${id}`),
  myWishlist: () => call<Item[]>("/me/wishlist"),
  putWish: (id: string) => send<void>("PUT", `/me/wishlist/${id}`),
  deleteWish: (id: string) => send<void>("DELETE", `/me/wishlist/${id}`),
  cart: () => call<CartOut[]>("/me/cart"),
  putCart: (id: string, qty: number, add = false) => send<CartOut>("PUT", `/me/cart/${id}`, { qty, add }),
  deleteCart: (id: string) => send<void>("DELETE", `/me/cart/${id}`),
  order: (b: { address: Address; memo?: string | null; save_address: boolean; add_to_cabinet: boolean }) =>
    send<Order>("POST", "/me/orders", b),
  orders: () => call<Order[]>("/me/orders"),
  orderDetail: (id: string) => call<Order>(`/me/orders/${id}`),
  cancelOrder: (id: string) => send<Order>("POST", `/me/orders/${id}/cancel`),
  confirmOrder: (id: string) => send<Order>("POST", `/me/orders/${id}/confirm`),
  confirmLine: (id: string, itemId: string) => send<Order>("POST", `/me/orders/${id}/items/${encodeURIComponent(itemId)}/confirm`),
  shipOrder: (id: string) => send<Order>("POST", `/me/orders/${id}/ship`),
  reorder: (id: string) => send<void>("POST", `/me/orders/${id}/reorder`),
  address: () => call<Address | null>("/me/address"),
  putAddress: (a: Address) => send<Address>("PUT", "/me/address", a),
  reviewable: () => call<Reviewable[]>("/me/reviewable"),
  myReviews: () => call<MyReview[]>("/me/reviews"),
};
