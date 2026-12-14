<p align="center"><img src="web/public/brand/oni-wordmark.svg" alt="oni" height="72"></p>

# oni · 나에게 맞는 영양제

지금 드시는 영양제와 겹치지 않게, 함께 먹으면 좋은 영양제를 추천하는 쇼핑 웹 서비스입니다.
지식 그래프(KG)로 학습한 **SPiKE 추천 모델**의 점수에 **후처리 규칙**(의약품 성분·중복 성분·알레르기·임신 등)을 더한
목록을 **SPiKE 추천 서버(MCP)**에서 받아 보여 주고, **AI 영양 도우미**(사이트의 Claude)가 일상 표현으로 묻는 고민·비교·
후기·섭취량 질문에 답합니다. 도우미의 추천은 **SPiKE 추천 에이전트(A2A)**에 묻습니다 (아래 'SPiKE 연결').

| | |
|---|---|
| 웹앱 | Next.js 16 · React 19 · Tailwind CSS 4 (`web/`) |
| 추천 서버 | FastAPI · SQLAlchemy · Alembic · NumPy (`api/`) |
| 데이터 | SPiKE 모델 번들(상품 18,129개, 사용자 15,593명), 식약처·NIH DSLD 기반 후처리 표, Amazon Reviews 2023 (리뷰 360만 개) |
| 결제 | KG이니시스 테스트 결제 (실제 승인 후 자동 환불) |

## 주요 기능

- **홈**: AI에게 바로 묻는 배너(배너 안에서 대화하며 상품 추천), 건강 고민별 추천, 오늘의 추천, 성분별 상품 둘러보기, 헤더의 실시간 인기 순위
- **맞춤 추천**: 영양제함(드시는 영양제)·구매 기록·건강 정보로 SPiKE 점수 + 후처리 규칙 1~12
- **전체 상품 · 랭킹**: 상품이 있는 성분만 필터로, 인기·리뷰·평점·가격 정렬, 대상(성인·여성·어린이…) 필터
- **상품 상세**: 추천 이유·겹치는 성분·섭취 주의, 함께 먹으면 좋은 영양제, 리뷰 요약(주제별 좋아요 비율·자주 나온 표현·원문)
- **AI 도우미** (사이트의 Claude, 키가 없으면 규칙 도우미): 고민 → 추천 (SPiKE 추천 에이전트), 두 상품 비교표(“방금 본 상품이랑 지금 상품 뭐가 달라?”), 후기 요약, 하루 섭취량 합계 vs 식약처 상한, 장바구니·영양제함 담기
- **회원**: 이메일·카카오·네이버·구글 로그인, 건강 정보(동의 시), 영양제함 재구매 알림, 장바구니, 주문·상품별 구매확정, 후기

## 빠른 실행 (Docker)

필요한 것: [Docker Desktop](https://www.docker.com/products/docker-desktop/) (Compose v2.24 이상)

```bash
git clone https://github.com/Dalliaaaaa/SW_Academy_2026.git oni
cd oni
docker compose up --build
```

처음 빌드는 몇 분 걸립니다. 다 켜지면 **http://localhost:8201** 을 엽니다 (API 문서: http://localhost:8202/docs). docker 로 켜면 웹 8201, API 8202 이고 로컬로 켜면(아래) 3000, 8000 입니다.
반드시 `localhost` 로 여세요 (`127.0.0.1` 로 열면 결제 후 돌아오는 주소가 달라집니다).

- **테스트 계정 3개**가 서버를 처음 켤 때 자동으로 만들어집니다. 학습 데이터의 실제 사용자 3명이라 구매 기록(주문)·리뷰·
  영양제함·관심이 채워져 있고, 홈에서 그 사람의 학습 벡터로 개인 추천이 나옵니다. 로그인 화면의
  **'데이터셋(아마존) 사용자로 로그인'** 에서 고르면 바로 들어가고, 이메일 로그인으로도 됩니다.

  | 이메일 | 비밀번호 | 모델 사용자 ID |
  |---|---|---|
  | amazon1@example.com | `oni-f4AzS-V_zO5waqxj` | AGTMX7DFJLYO4AUMQHKRZUXJUPMQ |
  | amazon2@example.com | `oni-XmZ82SPqAXdBcuUi` | AGKFN3OIHJSJV6F3V43G76POBJUA |
  | amazon3@example.com | `oni-_31zjz3p1a_g7I5k` | AG7Q3GE2X4D3MV4QWMCYLUYRZF4Q |

  계정 정보는 `api/data/amazon/demo_users.json`, 주문·리뷰는 `api/data/amazon/reviews.sqlite` 에서 만들어집니다 (`api/app/seed.py`).
- 회원 DB는 Docker 볼륨 `oni-db` 에 남습니다. 처음 상태로 돌리려면 `docker compose down -v`.
- 테스트: `docker compose exec api pytest`

### 리뷰 본문 (자동으로 받음, 약 1.4GB)

추천·상품·리뷰 수·별점·이미지·가격은 저장소의 데이터만으로 동작합니다. **리뷰 글 목록과 리뷰 요약**은 아마존 리뷰
원본 파일이 있어야 보이는데, 파일이 커서 구글 드라이브에 두었습니다.

- 다운로드 링크: **https://drive.google.com/drive/folders/10FSwIsletz1ZLm-6ou1bOK7EoPOOcMXG**

`docker compose up` 을 처음 하면 이 폴더에서 원본을 받아 `api/data/raw/interactions.jsonl` 로 풀어 둡니다
(인터넷 속도에 따라 몇 분, 그동안 웹은 서버를 기다림). 두 번째부터는 받지 않습니다.

- 받지 않고 바로 켜려면: `REVIEWS_URL= docker compose up --build` (리뷰 글·리뷰 요약만 비어 있음)
- 직접 넣으려면: 링크에서 받은 zip 을 풀어 `api/data/raw/interactions.jsonl` 에 두고 `docker compose up`
- 자동으로 못 받으면(구글 드라이브의 다운로드 제한 등) 서버 로그에 `[oni]` 로 알려 주고, 리뷰 글 없이 켜집니다.

## 저장소 구성

```
oni/
├─ docker-compose.yml        api + web 두 컨테이너
├─ api/                      FastAPI 추천 서버
│  ├─ app/                   추천(engine·rules·service, SPiKE 연결 spike), AI 도우미(chat_claude, 규칙 도우미 agent,
│  │                         도구 agent_tools), 회원(me·auth·oauth), 결제(payments), 리뷰(reviews·review_digest),
│  │                         카탈로그(catalog)
│  ├─ migrations/            회원 DB 마이그레이션 (Alembic, 켜질 때 자동 적용)
│  ├─ tests/                 pytest (규칙·SPiKE 연결·실제 번들·회원 DB·결제·AI 도우미)
│  ├─ tools/                 데이터 만들기 스크립트 (아마존 리뷰 색인, 이미지, 주문 내보내기)
│  └─ data/
│     ├─ bundle/             SPiKE 모델 번들 (export_supplement_v2: 벡터·ID·KG·manifest)
│     ├─ text_item/ text_user/   상품·사용자 텍스트 투영 벡터
│     ├─ reference/          후처리 표 (성분·건강 목표·식약처 주의·알레르기·라벨 함량)
│     ├─ amazon/             아마존 리뷰 색인(reviews.sqlite)·이미지·가격·데이터셋 사용자 3명
│     ├─ raw/                리뷰 본문 원본 (구글 드라이브에서 받음, git 제외)
│     └─ demo_bundle/        테스트용 작은 번들
├─ web/                      Next.js 웹앱 (app/ 화면, components/, lib/ API·상태)
└─ docs/DB.md                회원 DB·리뷰 DB 설계와 데이터 출처
```

## Docker 없이 실행 (개발 모드, Mac)

필요한 것: Python 3.10+, Node.js 20+

**1. 추천 서버** (터미널 1)

```bash
cd api
python3 -m venv .venv && source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env          # 소셜 로그인 키를 넣을 곳 (비워 두면 개발용 로그인)
python -m uvicorn app.main:app --reload --port 8000 --env-file .env
```

`uvicorn` 대신 `python -m uvicorn` 으로 켜야 가상환경(.venv)의 패키지를 씁니다.

**2. 웹앱** (터미널 2)

```bash
cd web
cp .env.example .env.local
npm install
npm run dev
```

http://localhost:3000 을 엽니다. 테스트는 `cd api && pytest`.

**회원 DB**: 서버를 켜면 `api/data/service.db`(SQLite)가 생기고, 마이그레이션으로 최신 구조까지 자동으로 올라갑니다.
설계와 PostgreSQL 로 옮기는 법은 [docs/DB.md](docs/DB.md).

## 데이터 연결 (KG → 모델 → 후처리 → 서버 → 웹)

```
supplement-kg-v2 ──▶ mySPiKE 학습 ──▶ ~/Downloads/export_supplement_v2        (모델 벡터 + KG 속성)
                                  ├─▶ ~/Downloads/export_supplement_v2_text   (상품 텍스트 벡터)
                                  └─▶ ~/Downloads/export_supplement_v2_text_user (사용자 텍스트 벡터)
submission_supplement_v2/reference ──▶ 후처리 규칙 (api/app/rules.py)
supplement_submission_v1/.../raw/interactions.jsonl ──▶ api/data/amazon (아마존 리뷰·데이터셋 사용자 3명)
```

서버는 켜질 때 아래 순서로 폴더를 찾습니다. 환경변수로 바꿀 수 있고, `TEXT_ITEM_DIR=` 처럼 비우면 그 폴더를 쓰지 않습니다.

| 무엇 | 환경변수 | 기본 |
|---|---|---|
| 모델 번들 | `BUNDLE_DIR` | `api/data/bundle` (저장소에 포함), 없으면 `~/Downloads/export_supplement_v2`, 없으면 `api/data/demo_bundle` (가짜 상품) |
| 상품 텍스트 벡터 | `TEXT_ITEM_DIR` | `api/data/text_item` (저장소에 포함), 없으면 `~/Downloads/export_supplement_v2_text` |
| 사용자 텍스트 벡터 | `TEXT_USER_DIR` | `api/data/text_user` (저장소에 포함, 지금은 버전 확인만) |
| 후처리 표 | `REFERENCE_DIR` | `~/Downloads/submission_supplement_v2/reference`, 없으면 `api/data/reference` |
| 아마존 리뷰·데이터셋 사용자 | `AMAZON_DIR` | `api/data/amazon` (저장소에 포함: 리뷰 색인·이미지·가격) |
| 리뷰 본문 원본 | `AMAZON_RAW` | `api/data/raw/interactions.jsonl` (구글 드라이브에서 받음), 없으면 `~/Downloads/supplement-kg-v2/...` |

켜질 때 확인하는 것 (틀리면 어느 폴더가 문제인지 말하고 서버가 멈춥니다):
- 번들의 벡터·ID 파일이 manifest 의 sha256 과 같은지
- 텍스트 벡터 폴더의 `modelVersion` 이 번들과 같은지 (다른 학습의 벡터는 섞으면 안 됨), 상품 순서가 같은지

지금 무엇을 쓰고 있는지는 http://localhost:8202/health (로컬: 8000) 에 나옵니다.

## SPiKE 연결 (추천 목록 = MCP, 도우미의 추천 = A2A)

추천 점수와 후처리 규칙은 SPiKE 추천 서버(mySPiKE-serving)에 있습니다. 사이트는 서버에 묻고, 받은 목록에 사이트의 말로
카드 문구를 붙입니다 (`api/app/spike.py`, `api/app/service.py`).

```
웹 ──▶ api (이 저장소) ──MCP recommend──▶ SPiKE MCP 서버 (모델 + specs/supplement.json 규칙)
        └ AI 영양 도우미 (Claude) ──A2A──▶ SPiKE 추천 에이전트 ──▶ 같은 MCP 서버
```

| 화면 | 보내는 것 | 기준 |
|---|---|---|
| 맞춤 추천, AI 찾기, 장바구니 '함께 사면 좋은' | `user_id` (학습 데이터의 회원) + `user_items` (영양제함·장바구니), `inputs` | 회원이면 구매 기록 모델 (`source: model`), 아니면 영양제함 (`similar`) |
| 상품 상세 '함께 먹으면 좋은' | `viewing_item` + (회원이면 `user_id`, 영양제함이 있으면 `user_items`) | 규칙 10~12 는 보고 있는 상품으로 |
| 관심 '비슷한 상품' | `purpose: "similar"`, `user_items` = 관심 상품 | 학습 벡터의 코사인 |
| 랭킹, 기준이 없는 목록 (손님·빈 영양제함) | 보내지 않음 | 사이트의 인기 순 + 사이트 규칙 (예전 그대로, `popular`) |

- `inputs`: `goals` (AI 찾기에서 고른 목표, `goal:eye`) + 건강 정보 동의한 회원만 `pregnancy`, `allergies`, `diet: vegan`.
- 카드 문구: 이유(함께 먹으면 좋아요, 자주 사시는 브랜드, 목표)는 SPiKE 가 적용했다고 알려 준 규칙(`applied`)을 사이트의 말로
  바꾼 것이고, 주의(알레르기, 임신·수유, 이미 드시는 성분)는 사이트가 늘 직접 확인합니다 (`rules.reasons()`·`cautions()`).
- SPiKE 에는 '상품 없이 성분만 입력한 영양제함'(`taking_ingredients`) 규칙이 없어, 받은 뒤 사이트가 그 주성분을 뺍니다.
- 도우미의 추천 이유 (SPiKE 단계 B): A2A 답의 상품마다 `reason` 은 카드의 첫 줄(`Rec.reason`, 연한 초록 상자)로, 목록의
  `reason_summary` 는 카드 위 한 줄로 코드가 그대로 붙입니다. 그 카드에는 사이트의 추천 문구를 빼고 주의 문구만 아래에 남깁니다
  (이유가 없는 카드는 예전 문구 그대로). 홈 배너의 고른 상품도 같습니다. 사이트 Claude 는 답 글에서 한두 개의 이유만 그 안에서
  말합니다. 추천 목록(MCP)에는 SPiKE 이유가 없습니다.
- SPiKE 에 닿지 않거나 `SPIKE_KEY` 가 없으면 사이트의 인기 순 + 규칙으로 대신하고 `source: "fallback"`, 화면에
  '대체 목록이에요' 안내가 나옵니다.

설정 (환경변수, `docker-compose.yml`): `SPIKE_KEY` (사이트 접근 키 `spk_supplement_…`, git 에 올리지 않음),
`SPIKE_MCP_URL` (기본 `http://127.0.0.1:9301/mcp`, Docker 안에서는 `http://host.docker.internal:9301/mcp`),
`SPIKE_AGENT_URL` (기본 `http://127.0.0.1:9302/`), `ANTHROPIC_API_KEY` (+ 필요하면 `ANTHROPIC_WORKSPACE_ID`),
`SITE_CHAT_MODEL` (기본 `claude-haiku-5-5`). Docker 로 켤 때는 SPiKE 서버를 `--host 0.0.0.0` 로 켜야 컨테이너가 닿습니다.

### 예전 사이트 규칙과 달라진 점

SPiKE 쪽(하네스와 supplement 명세 v2)을 고쳐 사이트 규칙을 그대로 지킨 것과, 달라진 것입니다.

| 무엇 | 예전 (사이트 안) | 지금 (SPiKE) |
|---|---|---|
| 규칙 1~12, 기타 1-1, 1-2, 1-8 | `rules.py` | 같은 규칙을 SPiKE 명세로 (주성분·성분·함께 먹는 성분 표, 전용 대상 제한) |
| KG v2 에서 빠진 비타민 C·D, 마그네슘, 아연 | 켜질 때 되살림 | SPiKE 의 규칙 전용 속성 파일에서 같은 방법으로 되살림 (주성분 1,897개 상품, 성분 3,753개 상품) |
| 알레르기 (기타 1-6) | DSLD 라벨, 없으면 성분 + 상품명, 'gluten-free' 는 글루텐 아님 | 같은 방법으로 만든 `has_allergen`, 강하게 내리기 |
| 임신·수유 주의 성분 | 약하게 내리기 | 같음 (명세의 규칙 19) |
| 건강 목표 (기타 1-3) | 목표 성분만 남김 | 목표 성분은 아주 강하게, 기능성·효과는 조금 올리기 (팀 회신은 '올리기') |
| 비건 | 쓰지 않음 | 동의한 회원이 비건이면 비건 상품만 |
| 점수 올리기·내리기의 크기 | 후보 점수 표준편차 단위 (`config.BOOST`) | SPiKE 의 단계 (기준마다의 점수 폭에 곱함) |
| 상세 '함께 먹으면 좋은' 점수 | 보고 있는 상품 코사인 0.5 + 회원 점수 0.5 | 회원·영양제함 기준, 없으면 보고 있는 상품 |
| 관심 '비슷한 상품' | 학습 벡터 코사인과 텍스트 벡터 코사인을 반씩 | 학습 벡터 코사인만 (`purpose: similar`) |

### 재 본 것 (모두 실제 번들, Claude 없이)

- **텍스트 벡터 섞기** (테스트 기간 사용자 3,000명, Recall@10): 섞지 않음 0.0499, 0.25 → 0.0492, **0.5 (예전 사이트) → 0.0457 (8% 낮음)**,
  0.75 → 0.0421. 구매가 적은 상품을 찾아 주는 효과는 이 데이터로는 확인할 수 없어(해당 사용자 3명), 효과가 작다고 보고 뺐습니다.
- **'함께 먹으면 좋은'** (600명, 8개, 테스트 기간 구매가 목록에 든 비율): 영양제함만 있는 새 회원 예전 0.0082 → 지금 0.0291,
  손님 0.0084 → 0.0119. 데이터 속 회원은 번들 구매에 테스트 구매가 모두 들어 있어 잴 수 없음 (예전과 겹치는 상품 5.9/8).
- **규칙** (300명, 영양제함에 성분 상품 하나): 이미 먹는 주성분이 다시 나온 수 예전 명세 535 → 지금 0 (사이트 0), 목록 안
  같은 주성분 302 → 0, 사이트 목록과 겹침 7.6 → 9.3/10. 임신 중 회원의 주의 성분 상품 수: 사이트 5.8, 지금 6.0 (목록당).
- **건강 목표의 세기** (120명 × 목표 6개, 목록 10개 중 목표 성분이 주성분인 상품): '강하게 올리기' 1.2개 (목표를 골라도
  목록이 거의 그대로), '아주 강하게' 2.4개 (모델 점수 평균 −0.13). 그래서 목표 성분 올리기는 '아주 강하게'로 했습니다.
  예전처럼 목표 성분만 남기면 '1 주성분 1개' 규칙 때문에 목록이 짧아집니다 (눈 건강은 성분 6개라 최대 6개).
- **관심 '비슷한 상품'** (300명, 관심 2개, 5개): `purpose: similar` 는 사이트 목록과 5.0/5 겹침 (같은 주성분 상품 수도
  1.27 로 같음). `user_items` 로 보내면 1.8/5 였습니다.

### 아마존 리뷰와 데이터셋 사용자 3명 (자동)

서버를 켜면 `api/data/amazon/reviews.sqlite` 가 없을 때 `interactions.jsonl` 을 찾아 알아서 만듭니다
(처음 한 번 몇 분, 서버 터미널에 진행이 찍힘). 찾는 곳: `AMAZON_RAW`, 없으면
`~/Downloads/supplement-kg-v2/data/supplement(_v2)/raw/interactions.jsonl`, `~/Downloads/supplement_submission_v1/...`.
번들을 새 학습으로 바꾸면(modelVersion 이 다르면) 다시 만듭니다. 손으로 만들려면 `python tools/build_amazon_data.py <파일>`.

`reviews.sqlite`(번들 상품의 아마존 리뷰 전부의 색인과 상품별 리뷰 수·평점, 100MB 안팎. 본문은 원본 파일에서 읽으므로
원본을 지우지 마세요)와 `demo_users.json`(학습 데이터 사용자 중
무작위 3명)이 생기고, 그 3명이 회원으로 만들어집니다. 무엇이 들어 있는지는 http://localhost:8201/admin/data (로컬: 3000)
(개발용, [docs/DB.md](docs/DB.md)).

| 화면 | 데이터셋에서 |
|---|---|
| 로그인 | 이메일 로그인 위 '데이터셋(아마존) 사용자로 로그인' 목록에서 고르면 이메일·비밀번호가 채워짐 → 로그인. 이메일은 `amazon1@example.com`~`amazon3@example.com`, 비밀번호는 계정마다 무작위로 만들어 `api/data/amazon/demo_users.json` 에 있음 (쉬운 비밀번호는 브라우저가 '유출된 비밀번호' 경고를 띄워서). 고른 계정은 비밀번호를 폼으로 내지 않고 로그인해 브라우저 경고·저장 창이 안 뜸 |
| 주문 내역 | 그 사람이 리뷰한(= 산) 상품을 같은 날끼리 주문 하나로, 모두 배송완료 |
| 내 리뷰 | 별점·제목·본문 그대로 (웹에서 고치고 지울 수 있음) |
| 영양제함 | 마지막 구매일에서 180일 안에 산 상품 (최대 8개) |
| 관심 | 그보다 전에 사서 별점 4 이상 준 상품 (최대 6개). 데이터셋에 '관심' 기록이 없어서 정한 규칙 |
| 홈 추천 | 학습된 그 사람의 사용자 벡터 (source: model) |
| 상품 카드·상세 | 아마존 리뷰 수·평균 별점·별점 분포, 리뷰 목록 (최신순·별점 높은순·낮은순, 20개씩 더 보기) |

다른 3명을 뽑으려면 `--seed 7` 처럼 바꿔 다시 만들고 `python -m app.seed --reset`.
`reviews.sqlite`(약 85MB)는 저장소에 들어 있습니다. 본문 원본(1.4GB)만 구글 드라이브에서 받습니다 (위 '리뷰 본문 받기').

### 상품 이미지 (자동)

KG·번들에는 이미지가 없어서, 서버가 켜질 때 `api/data/amazon/item_images.csv` 가 없으면 **뒤에서** Amazon Reviews 2023
메타(`meta_Health_and_Household.jsonl.gz`)를 McAuley Lab 주소에서 스트리밍해 번들 상품의 대표 이미지 주소만 모읍니다
(약 3분, 인터넷 필요, 디스크는 거의 안 씀). 그동안 서버는 그대로 쓰고, 다 모이면 다시 켜지 않아도 사진이 나옵니다.
사진은 내려받지 않고 아마존 CDN 주소만 저장합니다. 메타 파일을 내려받아 두었으면 `AMAZON_META=<파일>`.
손으로: `python tools/fetch_item_images.py`. 주소가 없거나 안 열리는 상품은 알약 그림으로 보입니다.

### 가격

아마존 상품 정보(메타)의 가격(달러, 2023년 수집 당시)을 그대로 보여 줍니다. 가격이 없는 상품은 같은 분류(in_category)의
중간 가격을 '약 $12.34'(예상가)로 보여 줍니다. 결제는 `USD_KRW` 환율(기본 1,400원)로 바꾼 원화(100원 단위)로 합니다.
가격은 상품 이미지와 함께 `api/data/amazon/item_meta.csv` 에 모이고, 없으면 서버가 켜질 때 뒤에서 모읍니다 (약 3분, 인터넷 필요).

### 결제 (KG이니시스 테스트, 자동 환불)

주문서의 '결제하기' → 이니시스 결제 화면으로 **페이지 이동** → 카드 인증 → 웹 `/pay/return` → 서버가 승인 → 주문 '결제완료'.
기본은 이니시스 **테스트 상점 INIpayTest** 라서 **실제 카드로 승인이 나고**, 서버가 `AUTO_REFUND_MINUTES`(기본 3분) 뒤
INIAPI 로 전체 취소(환불)합니다. 주문 상세에 남은 시간과 '지금 환불하기'가 있고, 서버가 꺼져 있었으면 다음에 켜질 때
밀린 환불부터 합니다. 결제하지 않고 30분이 지난 주문(결제 대기)은 자동으로 취소됩니다. 코드는 `api/app/payments.py`.

- **결제창 방식 `PAY_VIEW`**: 기본 `redirect`(이니시스 모바일웹, 페이지 이동). 크롬은 인터넷 사이트가 iframe 안에서
  `localhost` 로 이동하는 것을 막기 때문에(Local Network Access), 화면 위에 띄우는 `layer`(웹표준결제) 방식은
  localhost·Docker 에서 닫기·결과 이동이 막힙니다. https 실제 도메인에 올릴 때만 `PAY_VIEW=layer` 를 쓰세요.
- 이니시스는 결과·닫기 주소가 결제를 시작한 화면과 같은 도메인이길 요구합니다(V023). 그래서 결과는 웹(`/pay/return`)이
  받아 서버(`/payments/inicis/return`)로 넘깁니다. 브라우저로 여는 주소와 `WEB_URL` 이 같아야 합니다
  (`localhost:3000` 으로 열면 `WEB_URL=http://localhost:3000`, `127.0.0.1` 로 열면 안 됨).
- 결제를 취소하거나 실패하면 주문서로 돌아와 사유를 보여 줍니다. 결제하지 않은 주문은 주문 내역에 보이지 않습니다.
- 결제를 끄려면 `PAYMENTS=` (결제 없이 바로 '결제완료' 주문, 개발용).

### AI 영양 도우미가 할 수 있는 것 (`api/app/chat_claude.py`, 도구는 `agent_tools.py`)

사이트의 Claude(`SITE_CHAT_MODEL`, 기본 Haiku 5.5)가 손님의 말을 읽고 도구를 골라 부릅니다. 추천 목록은 Claude 가
만들지 않고 `ask_spike` 로 SPiKE 추천 에이전트(A2A)에 묻습니다 (데이터 속 회원은 `user_id`, 아니면 영양제함, 고른 목표와
동의한 건강 정보는 `inputs`). 추천 에이전트가 되물으면 사이트가 먼저 답합니다: 성분·목표 조건이면 그 주성분의 상품(인기 순),
말 속 상품이면 사이트 검색, 이름이 없으면 영양제함. 그 밖의 질문은 손님에게 전합니다.
`ANTHROPIC_API_KEY` 가 없거나 Claude API 가 고장이면 예전 규칙 도우미(`agent.py`, 낱말 표)가 같은 모양으로 답합니다.

| 말하면 | 하는 일 |
|---|---|
| "출근하면 피곤하고 손톱이 잘 부러져" | 일상 표현에서 건강 목표·성분을 찾아 추천 (표현 사전을 넓힘, 띄어쓰기 무시) |
| "1번 후기 어때?" (상품 화면에선 "후기 어때?") | 최근 아마존 리뷰를 효과·부작용·맛·냄새·삼키기·가격·포장 별로 세고, 별점 높은/낮은 리뷰의 대표 문장(원문)을 표로 |
| "내 영양제 다 같이 먹어도 돼?" | 영양제함·장바구니(·보고 있는 상품)의 라벨 함량을 성분별로 더해 식약처 1일 섭취량 상한과 비교한 표 (라벨 함량이 있는 약 4천 개 상품만) |
| "첫 번째랑 두 번째 비교해줘" | 브랜드·주성분·제형·가격·평점·주요 함량·리뷰 장단점·드시는 영양제와의 관계 비교표 |
| "1번 영양제함에 추가해" / "전부 장바구니에 담아줘" / "2번 찜해줘" | 바로 넣어 줌 (로그인한 회원) |

도우미 창은 윗부분(닫힌 버튼은 버튼 자체)을 잡고 끌면 화면 어디로든 옮겨지고, 위치를 기억합니다. 두 번 누르면 원래 자리로.

### 텍스트 벡터를 어디에 쓰나

- 지금은 켜질 때 같은 학습의 벡터인지 확인만 합니다. 예전에는 관심 화면 '비슷한 상품'에 반씩 섞었지만, 재 보니 정확도가
  낮아져(Recall@10 8% 낮음) 뺐습니다 (위 'SPiKE 연결'의 '재 본 것').

### KG v2 에서 빠진 성분 되살리기 (후처리 전용)

supplement_v2 KG 는 너무 많은 상품에 붙은 노드를 지워서 **비타민 C·D, 마그네슘, 아연이 kg.csv 에 없습니다**.
그대로 두면 'D3 산 사람에게 D3 또 추천 안 하기', 'D3 → K2·마그네슘' 같은 규칙이 이 성분들을 못 봅니다.
서버는 켜질 때 이 성분만 DSLD 라벨(`item_doses.csv`) → 분류 이름(`in_category: Vitamin D`) → 상품명 순서로
규칙용 성분에 다시 붙입니다 (모델에는 영향 없음). 몇 개를 붙였는지는 `bundle.restored` 에 남습니다.

### 후처리 표 (reference)

`~/Downloads/submission_supplement_v2/reference` 가 있으면 그 폴더를 씁니다. 없으면 `api/data/reference` 의 복사본(ingredients, routines, goal_map, health_goals, allergens, mfds_cautions, item_allergens, item_doses)을 씁니다. 다른 곳이면 `REFERENCE_DIR=...` 로 지정합니다. `item_allergens.csv`·`item_doses.csv` 는 NIH DSLD 라벨에서 뽑은 상품별 알레르기·성분 함량입니다 (실제 상품 ID 용).

## 규칙이 어디 있나

추천 목록의 규칙은 SPiKE 서버의 명세(mySPiKE-serving `specs/supplement.json`)가 적용합니다. 아래 사이트 코드는 랭킹,
기준이 없는 목록, SPiKE 에 닿지 않을 때의 대체 목록, 카드 문구에 씁니다. 달라진 점은 위 'SPiKE 연결'의 표에 있습니다.

| 요청서 | 내용 | 코드 |
|---|---|---|
| 규칙 1·2 | 반입 차단·의약품 성분 빼기 (`kr_status`) | `api/app/rules.py` `apply()` |
| 규칙 3·4 | 산 상품의 다른 버전, 같은 주성분 빼기 | 〃 |
| 규칙 5 | 같이 먹는 성분 강하게 올리기 (complements, 양방향) | 〃 |
| 규칙 6·7 | 산 브랜드·같은 대상 약하게 올리기 | 〃 |
| 규칙 8·9 | 목록 안 같은 주성분 1개, 같은 브랜드 3개 | 〃 |
| 규칙 10~12 | 상세 페이지: 보고 있는 상품 기준 | 〃 (`viewing`) |
| 기타 1-1 | 어린이·영유아·임산부 전용 상품 제한 (대상값은 `config.RESTRICTED_TARGETS`) | 〃 |
| 기타 1-2, 1-8 | 영양제함·장바구니 = 산 상품처럼 | `rules.context_from()` |
| 기타 1-3 | 건강 목표 → 성분으로 좁히기 | 〃 (`goals`) |
| 기타 1-6 | 알레르기·임신 주의 + 점수 내리기 (건강정보 동의한 경우만) | 〃 |
| 기타 1-4 | 후보를 목록 길이의 10배 뽑기 | `config.CANDIDATE_FACTOR` |

'약하게/강하게/아주 강하게'는 `api/app/config.py` 의 `BOOST` 값(후보 점수 표준편차 단위)으로 정했습니다. 결과를 보며 함께 맞출 값입니다.

## API

| 화면 | 엔드포인트 |
|---|---|
| 홈 개인 추천 | `POST /recommend` |
| 홈 많이 찾는 영양제 | `GET /ranking` |
| 검색 | `GET /items?q=` |
| 상품 상세 (추천 이유·겹침·함께 먹으면 좋은) | `GET /items/{id}`, `POST /items/{id}/context` |
| 리뷰 CRUD | `GET/POST /items/{id}/reviews`, `PUT/DELETE /items/{id}/reviews/{rid}` |
| 관심 (AI 코멘트·비슷한 상품) | `POST /wishlist/comments` |
| 장바구니 (성분 겹침·알레르기·함께 사면 좋은) | `POST /cart/check` |
| AI 도우미 | `POST /agent/chat` |
| 가입 화면 선택지 | `GET /meta` |

## 소셜 로그인 설정

각 서비스에 앱을 등록하고 키를 `api/.env` 에 넣으면 그 버튼이 실제 로그인으로 바뀝니다. 키가 없는 버튼은 개발용 로그인으로 동작합니다.
콜백(리다이렉트) 주소는 모두 **추천 서버** 주소입니다. 배포하면 `localhost` 부분을 실제 도메인으로 바꿔 등록하고 `PUBLIC_API_URL`, `WEB_URL` 도 바꿉니다.

| 서비스 | 등록하는 곳 | 등록할 콜백 주소 | .env |
|---|---|---|---|
| 카카오 | developers.kakao.com → 앱 만들기 → 카카오 로그인 활성화, 리다이렉트 URI 등록, 동의항목에서 닉네임 | `http://localhost:8000/auth/kakao/callback` | `KAKAO_CLIENT_ID`(REST API 키), 보안에서 시크릿을 켰으면 `KAKAO_CLIENT_SECRET` |
| 네이버 | developers.naver.com → 애플리케이션 등록 → 사용 API '네이버 로그인', 서비스 URL `http://localhost:3000` | `http://localhost:8000/auth/naver/callback` | `NAVER_CLIENT_ID`, `NAVER_CLIENT_SECRET` |
| 구글 | console.cloud.google.com → API 및 서비스 → OAuth 동의 화면 → 사용자 인증 정보 → OAuth 클라이언트 ID(웹 애플리케이션) | 승인된 리디렉션 URI: `http://localhost:8000/auth/google/callback` | `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` |

- 네이버는 검수 전 '개발 중' 상태에서는 등록한 멤버 계정만 로그인될 수 있습니다. 구글도 동의 화면이 '테스트' 상태면 테스트 사용자로 등록한 계정만 됩니다.
- 운영에서는 `DEV_LOGIN=0` 으로 개발용 로그인을 끕니다.
- 흐름과 보안(일회용 state, 돌아갈 주소 제한, 토큰을 주소 # 뒤로 전달)은 `api/app/oauth.py` 맨 위 설명에 있습니다.

## DB 구조를 바꿀 때 (마이그레이션)

`api/app/models.py` 를 고친 뒤:

```bash
cd api
alembic revision --autogenerate -m "users 에 phone 추가"   # migrations/versions/ 에 변경 스크립트가 생김. 열어서 확인
alembic upgrade head                                     # 적용 (서버를 켜도 자동 적용)
alembic downgrade -1                                     # 잘못됐으면 한 단계 되돌리기
```

변경 스크립트는 코드와 함께 저장소에 올려서, 팀원 PC와 운영 서버가 같은 순서로 DB를 바꾸게 합니다.

## 아직 데모인 부분

- **결제**: KG이니시스 테스트 결제만 (실제 상점 키를 넣으면 실결제, 위 '결제' 참고).
- **AI 도우미**: 사이트의 Claude 는 `ANTHROPIC_API_KEY` 가 있을 때만 켜집니다 (없으면 규칙 도우미). 추천 상품은 늘 SPiKE 를 거치므로 의약품 성분이나 이미 먹는 성분이 나오지 않습니다.
- **재고**: 없습니다. 가격·이미지는 아마존 메타(2023)에서 가져옵니다. 재구매 알림의 남은 날짜는 영양제함에 '한 통에 며칠분'을 입력하면 계산합니다.
