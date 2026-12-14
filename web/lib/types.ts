export type Ingredient = { id: string | null; name: string };

export type Item = {
  id: string;
  name: string;
  brand: string | null;
  main: Ingredient | null;
  ingredients: string[];
  form: string | null;
  category: string | null;
  intended_for: string[];
  price: number | null; // 결제 금액 (원) = price_usd x 환율
  price_usd: number | null; // 아마존 가격 (달러)
  price_estimated: boolean; // 가격이 없어 같은 분류의 중간 가격으로 채운 예상가
  image: string | null;
  review_count: number; // 데이터셋(아마존) 리뷰 수
  rating_avg: number | null;
};

export type Note = { kind: "reason" | "caution"; text: string; level: "good" | "warn" | "info" };

/** reason: SPiKE 의 추천 이유 (도우미가 SPiKE 추천 에이전트에게 받은 상품만). 있으면 카드 첫 줄 */
export type Rec = { item: Item; score: number; notes: Note[]; reason?: string | null };

export type Pregnancy = "none" | "planning" | "pregnant" | "lactating";

export type Profile = {
  user_id?: string | null;
  name?: string | null;
  sex?: "female" | "male" | null;
  birth?: string | null;
  allergens: string[];
  pregnancy: Pregnancy;
  vegan: boolean;
  on_medication: boolean;
  taking: string[];
  taking_ingredients: string[];
  goals: string[];
  health_consent: boolean;
};

export type Review = {
  id: string;
  item_id: string;
  author: string;
  rating: number;
  text: string;
  created_at: string;
  updated_at: string;
  mine: boolean;
  source: "member" | "amazon"; // member: 이 서비스 회원, amazon: 데이터셋 리뷰
  title: string | null;
  verified: boolean;
  helpful: number;
};

export type ReviewSort = "recent" | "rating_high" | "rating_low";

export type ReviewSummary = { count: number; avg: number | null; dist: number[]; members: number; amazon: number };

/** 로그인 화면의 데이터셋(아마존) 사용자 계정. 개발용(DEV_LOGIN)일 때만 서버가 보낸다. */
export type DemoAccount = { n: number; nickname: string; email: string; password: string; model_user_id: string; reviews: number };

export type Option = { id: string; name: string };

export type ChatTable = { columns: string[]; rows: string[][] };

/** 도우미 답: 글, 상품, 목표, 표(리뷰 요약·하루 섭취량·비교), 담아 준 것 */
export type ChatReply = {
  reply: string;
  goals: string[];
  items: Rec[];
  reason_summary?: string | null;     // SPiKE 의 이유 요약 (카드 위 한 줄)
  table?: ChatTable | null;
  actions?: { target: "cabinet" | "cart" | "wishlist"; items: string[] }[];
};

export type Health = {
  consent_at: string;
  allergens: string[];
  pregnancy: Pregnancy;
  vegan: boolean;
  on_medication: boolean;
};

export type Me = {
  id: string;
  name: string | null;
  nickname: string | null;
  email: string | null;
  sex: "female" | "male" | null;
  birth_date: string | null;
  providers: string[];
  health: Health | null;
  goals: string[];
  model_user_id: string | null;
};

export type CabinetOut = {
  item: Item;
  started_at: string;
  days_per_pack: number | null;
  reorder_alert: boolean;
  days_left: number | null;
};

export type CartOut = { item: Item; qty: number };

export type SocialProvider = "kakao" | "naver" | "google";

/** 로그인됐으면 token, 처음 온 간편로그인 계정이면 signup_ticket (가입 화면을 내야 회원이 된다). */
export type TokenOut = {
  token: string | null;
  user_id: string | null;
  is_new: boolean;
  signup_ticket: string | null;
  provider: SocialProvider | null;
};

export type SignupBody = {
  ticket?: string | null;
  email: string;
  password?: string | null;
  agree_terms: boolean;
  name: string;
  nickname: string;
  sex: "female" | "male" | null;
  birth_date: string | null;
  health?: { consent: boolean; allergens: string[]; pregnancy: Pregnancy; vegan: boolean; on_medication: boolean };
};

export type Address = { recipient: string; phone: string; zipcode: string | null; address1: string; address2: string | null };

export type OrderStatus = "pending" | "paid" | "shipping" | "delivered" | "cancelled" | "refunded";

export type Payment = {
  id: string;
  provider: string;
  status: "ready" | "approved" | "failed" | "refunded" | "refund_failed";
  amount: number;
  card_num: string | null;
  appl_num: string | null;
  approved_at: string | null;
  refund_due_at: string | null;
  refunded_at: string | null;
  error: string | null;
};

export type PaymentsConfig = { enabled: boolean; provider: string; mid: string; test: boolean; auto_refund_minutes: number | null; test_amount: number | null; close_js?: string; view?: "layer" | "redirect" };

export type OrderLine = {
  item: Item | null;
  item_id: string;
  qty: number;
  unit_price: number | null;
  reviewed: boolean;
  confirmed_at?: string | null; // 이 상품 '받았어요'(구매 확정) 시각
  can_confirm?: boolean; // 이 상품만 확정할 수 있는지
};

/** 상품 목록 필터: 성분 ID, 대상(성인·어린이…), 정렬 */
export type SortId = "popular" | "reviews" | "rating" | "price_low" | "price_high";
export type ItemFilter = { q?: string; ingredient?: string; target?: string; sort?: SortId | "" };
export type Facet = { id: string; name: string; count: number };
export type Facets = { ingredients: Facet[]; targets: Facet[] };

/** 상품 상세 리뷰 요약: 주제별 언급·좋게 말한 비율, 자주 나온 표현 */
export type ReviewDigest = {
  total: number;
  read: number;
  enough: boolean;
  summary: string;
  aspects: { name: string; mentions: number; good_pct: number; good_quote: string | null; bad_quote: string | null }[];
  complaint: { name: string; count: number } | null;
  phrases: { text: string; count: number; good_pct: number; lang: "en" | "ko" }[];
};

export type Order = {
  id: string;
  status: OrderStatus;
  created_at: string;
  shipped_at: string | null;
  delivered_at: string | null;
  cancelled_at: string | null;
  address: Address | null;
  memo: string | null;
  lines: OrderLine[];
  can_cancel: boolean;
  can_confirm: boolean;
  total: number | null;
  payment: Payment | null;
};

export type MyReview = { id: string; item: Item | null; item_id: string; rating: number; text: string; created_at: string };

export type Reviewable = { item: Item; order_id: string; delivered_at: string | null };

/** 도우미 대화 한 줄. 서버에 이전 대화로 보낼 때 items 는 상품 ID 만. */
export type ChatTurn = { role: "me" | "bot"; text: string; items: string[]; goals: string[] };

export type SignupTicket = {
  provider: SocialProvider;
  name: string | null;
  nickname: string | null;
  email: string | null;
  sex: "female" | "male" | null;
  birth_date: string | null;
  expires_at: string;
  existing: string | null;
};

/** (개발용) /admin/data 화면 */
export type AdminTable = { name: string; rows: number; columns: string[]; note: string };
export type AdminDb = {
  id: "service" | "amazon";
  name: string;
  path: string;
  size: number | null;
  kind: string;
  note: string;
  tables: AdminTable[];
  build?: Record<string, unknown> | null;
};
export type AdminOverview = {
  sources: { name: string; path: string; version: string | null; detail: string }[];
  databases: AdminDb[];
  demo_users: { email: string; nickname: string; model_user_id: string }[];
};
export type AdminRows = { db: string; table: string; columns: string[]; rows: unknown[][]; total: number; limit: number; offset: number };
