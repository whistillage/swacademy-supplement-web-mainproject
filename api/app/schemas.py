from typing import Literal

from pydantic import BaseModel, Field


class Profile(BaseModel):
    """What the web app knows about the person. Health fields are used only with health_consent."""
    user_id: str | None = None                  # a user in the trained model (SPiKE user_ids.txt), if any
    name: str | None = None
    sex: Literal["female", "male"] | None = None
    birth: str | None = None                    # YYYY-MM-DD
    allergens: list[str] = []                   # allergen ids: shellfish, fish, bee, soy, milk, tree_nut, gluten
    pregnancy: Literal["none", "planning", "pregnant", "lactating"] = "none"
    vegan: bool = False
    on_medication: bool = False
    taking: list[str] = []                      # item ids in 내 영양제함
    taking_ingredients: list[str] = []          # ingredient ids entered without a product
    goals: list[str] = []                       # goal ids (health_goals.csv)
    health_consent: bool = False


class IngredientOut(BaseModel):
    id: str | None
    name: str


class ItemOut(BaseModel):
    id: str
    name: str
    brand: str | None
    main: IngredientOut | None
    ingredients: list[str]                      # 한국어 이름
    form: str | None
    category: str | None
    intended_for: list[str]
    price: int | None = None                    # 결제 금액 (원) = price_usd x USD_KRW, 100원 단위
    price_usd: float | None = None              # 아마존 메타의 가격 (달러)
    price_estimated: bool = False               # 가격이 없어 같은 분류의 중간 가격으로 채운 '예상가'
    image: str | None = None
    review_count: int = 0                       # Amazon reviews of the dataset (raw/interactions.jsonl)
    rating_avg: float | None = None


class Note(BaseModel):
    kind: Literal["reason", "caution"]
    text: str
    level: Literal["good", "warn", "info"] = "info"


class Rec(BaseModel):
    item: ItemOut
    score: float
    notes: list[Note] = []
    reason: str | None = None                   # SPiKE 의 추천 이유 (도우미가 ask_spike 로 받은 상품만, 카드 첫 줄)


class RecommendRequest(BaseModel):
    profile: Profile = Field(default_factory=Profile)
    goals: list[str] = []                       # AI 찾기: keep only these goals' ingredients
    extra_owned: list[str] = []                 # e.g. cart items, treated as bought (기타 1-8)
    limit: int = 10


class ItemsRequest(BaseModel):
    profile: Profile = Field(default_factory=Profile)
    items: list[str]


class ChatTurn(BaseModel):
    """이전 대화 한 줄. 도우미가 보여 준 상품 ID 와 고른 목표를 함께 보내야 '아까 그거'를 알아듣는다."""
    role: Literal["me", "bot"]
    text: str = Field(default="", max_length=2000)
    items: list[str] = []
    goals: list[str] = []


class ChatRequest(BaseModel):
    profile: Profile = Field(default_factory=Profile)
    message: str = Field(max_length=500)
    viewing: str | None = None                  # item id when the chat is on a product page
    history: list[ChatTurn] = Field(default=[], max_length=40)
    recent: list[str] = Field(default=[], max_length=20)   # 최근 본 상품 ID, 최신 순 ('방금 본 상품'을 알아듣게)
