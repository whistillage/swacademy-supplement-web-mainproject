"""Paths and tuning values. Override any path with an environment variable."""

import os
from pathlib import Path

API_DIR = Path(__file__).resolve().parents[1]          # supplement-web/api
PROJECT_DIR = API_DIR.parent                           # supplement-web


def _first_existing(*paths: Path) -> Path:
    for p in paths:
        if p.exists():
            return p
    return paths[-1]


# SPiKE serving bundle: the export/ folder that tools/export_embeddings.py writes
# (user_emb.f32, item_emb.f32, user_ids.txt, item_ids.txt, purchases.txt, items.csv, kg.csv, auxs.csv,
#  relations.csv, manifest.json). BUNDLE_DIR, else ~/Downloads/export_supplement_v2 when it exists, else the demo bundle.
DOWNLOADS = PROJECT_DIR.parent                         # ~/Downloads (the KG and model exports sit here)


def _env_path(name: str, *fallbacks: Path) -> Path | None:
    """The path in the environment variable, else the first fallback that exists, else None.
    An empty variable (NAME=) turns the folder off."""
    v = os.getenv(name)
    if v is not None:
        return Path(v).expanduser() if v.strip() else None
    return next((p for p in fallbacks if p.exists()), None)


DEMO_BUNDLE_DIR = API_DIR / "data" / "demo_bundle"
# 실제 번들: BUNDLE_DIR, 없으면 저장소에 들어 있는 api/data/bundle, 없으면 ~/Downloads/export_supplement_v2, 없으면 데모
BUNDLE_DIR = _env_path("BUNDLE_DIR", API_DIR / "data" / "bundle", DOWNLOADS / "export_supplement_v2") or DEMO_BUNDLE_DIR

# Text vectors of the same training run (tools/export_text_vectors.py). Optional: without them the server runs as
# before. Their manifest modelVersion must equal the bundle's, or the server refuses to start (bundle.check_versions).
#   TEXT_ITEM_DIR: item_text_emb.f32 + item_ids.txt (상품 프로필 텍스트의 투영 벡터) -> 지금은 버전 확인만
#   TEXT_USER_DIR: user_text_emb.f32 (사용자 프로필 텍스트) -> 지금은 버전 확인만 (신규 회원 추천에 쓸 자리)
# (예전에는 '비슷한 상품'에 텍스트 벡터 코사인을 반씩 섞었다. 재 보니 Recall@10 이 8% 낮아져, 비슷한 상품도 SPiKE 의
#  학습 벡터만 쓴다: README 「SPiKE 연결」)
_real = BUNDLE_DIR != DEMO_BUNDLE_DIR
TEXT_ITEM_DIR = _env_path("TEXT_ITEM_DIR", *([API_DIR / "data" / "text_item", DOWNLOADS / "export_supplement_v2_text"]
                                             if _real else []))
TEXT_USER_DIR = _env_path("TEXT_USER_DIR", *([API_DIR / "data" / "text_user", DOWNLOADS / "export_supplement_v2_text_user"]
                                             if _real else []))

# SPiKE 추천 서버 (app/spike.py). 추천 목록은 MCP 서버의 recommend, AI 영양 도우미의 추천은 추천 에이전트(A2A).
# SPIKE_KEY 는 사이트 접근 키 (git 에 올리지 않는다). 비어 있으면 SPiKE 를 부르지 않고 사이트의 인기 순 + 규칙으로.
SPIKE_KEY = os.getenv("SPIKE_KEY", "").strip()
SPIKE_MCP_URL = os.getenv("SPIKE_MCP_URL", "http://127.0.0.1:9301/mcp")
SPIKE_AGENT_URL = os.getenv("SPIKE_AGENT_URL", "http://127.0.0.1:9302/")

# AI 영양 도우미 (app/chat_claude.py): 사이트의 Claude. ANTHROPIC_API_KEY (와 ANTHROPIC_WORKSPACE_ID) 가 없거나
# Claude API 가 고장이면 규칙 도우미(app/agent.py)가 답한다.
SITE_CHAT_MODEL = os.getenv("SITE_CHAT_MODEL", "claude-haiku-5-5")

# Amazon users and reviews of the dataset, made by tools/build_amazon_data.py from raw/interactions.jsonl.
#   reviews.sqlite: every review of the bundle's items (상품 상세의 리뷰 수·평점·리뷰 목록)
#   demo_users.json: 3 dataset users picked at random, seeded as members (주문·리뷰·영양제함·관심)
AMAZON_DIR = Path(os.getenv("AMAZON_DIR") or (API_DIR / "data" / "amazon"))
# 상품 이미지 주소를 모을 Amazon Reviews 2023 메타 (app/images.py). 내려받아 둔 파일이 있으면 그것, 없으면 주소에서
# 바로 스트리밍한다 (약 3분, 서버가 켜진 채로 뒤에서). AMAZON_META= 로 비우면 모으지 않는다 (알약 그림).
AMAZON_META_URL = ("https://mcauleylab.ucsd.edu/public_datasets/data/amazon_2023/raw/meta_categories/"
                   "meta_Health_and_Household.jsonl.gz")
_meta_local = _env_path("AMAZON_META", DOWNLOADS / "meta_Health_and_Household.jsonl.gz",
                        DOWNLOADS / "supplement-kg" / "data" / "sources" / "amazon" / "meta_Health_and_Household.jsonl.gz")
AMAZON_META = (str(_meta_local) if _meta_local else
               ("" if os.getenv("AMAZON_META") is not None else AMAZON_META_URL))

# 가격: 아마존 메타의 달러 가격을 보여 주고, 결제는 이 환율로 바꾼 원화로 (100원 단위 반올림)
USD_KRW = float(os.getenv("USD_KRW", "1400"))

# 원본 리뷰 파일. reviews.sqlite 가 없거나 다른 번들(modelVersion)로 만든 것이면 서버가 켜질 때 이것으로 다시 만든다
# (1.5GB, 몇 분). AMAZON_RAW= 로 비우면 자동으로 만들지 않는다.
AMAZON_RAW = _env_path("AMAZON_RAW",
                       API_DIR / "data" / "raw" / "interactions.jsonl",          # 구글 드라이브에서 받은 리뷰 원본 (README)
                       DOWNLOADS / "supplement-kg-v2" / "data" / "supplement_v2" / "raw" / "interactions.jsonl",
                       DOWNLOADS / "supplement-kg-v2" / "data" / "supplement" / "raw" / "interactions.jsonl",
                       DOWNLOADS / "supplement_submission_v1" / "data" / "supplement" / "raw" / "interactions.jsonl")

# Post-processing tables from the KG team (submission_supplement_v2/reference). The folder next to this
# project in Downloads is used when it exists, else the snapshot copied into api/data/reference.
REFERENCE_DIR = Path(os.getenv("REFERENCE_DIR") or _first_existing(
    PROJECT_DIR.parent / "submission_supplement_v2" / "reference",
    API_DIR / "data" / "reference",
))

LIST_LENGTH = 10            # items per recommendation list (request form: 10)
CANDIDATE_FACTOR = 10       # candidates = list length x 10 before the rules (request form, 기타 1-4)

# Score changes, in standard deviations of the candidates' model scores.
# The request form only says weak / strong / very strong; these are starting values to tune together.
BOOST = {"weak": 0.3, "strong": 1.0, "very_strong": 2.0}
PENALTY = {"weak": -0.3, "strong": -1.0}

# 기타 1-1: 이 대상(kg.csv intended_for)용 상품은, 그 대상 상품을 산 적이 있거나 임신·수유 중이라고 한 사람에게만.
# 실제 KG(supplement_v2)의 값은 children, infants, teens, pregnant and nursing women, women, men, athletes,
# adults 50 and older. 데모 번들의 값(kids, pregnant, prenatal)도 함께 둔다.
CHILD_TARGETS = {"children", "infants", "kids"}
PREGNANCY_TARGETS = {"pregnant and nursing women", "pregnant", "prenatal"}
RESTRICTED_TARGETS = CHILD_TARGETS | PREGNANCY_TARGETS

CAP_SAME_MAIN = 1           # rule 8
CAP_SAME_BRAND = 3          # rule 9

CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",")
