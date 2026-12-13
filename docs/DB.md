# DB 설계

## 지금 서버가 쓰는 DB와 데이터

| 무엇 | 파일 | 누가 바꾸나 | 내용 |
|---|---|---|---|
| **회원 DB** | `api/data/service.db` (SQLite, 운영은 PostgreSQL) | 웹에서 회원이 | 회원·로그인·건강 정보·영양제함·관심·장바구니·주문·결제(payments, KG이니시스)·회원 리뷰 (아래 표) |
| **리뷰 DB** | `api/data/amazon/reviews.sqlite` (SQLite, 읽기 전용, 100MB 안팎) | 서버가 켜질 때 한 번 만들고 그 뒤로 안 바꿈 | 데이터셋(아마존) 리뷰의 색인: `reviews`(상품·별점·시각·원본 파일 속 위치), `user_reviews`(학습 데이터 사용자의 리뷰), `item_stats`(상품별 리뷰 수·별점 합·별점별 수). **본문은 원본 `interactions.jsonl` 에서 그때그때 읽음** |
| 상품 이미지·가격 | `api/data/amazon/item_meta.csv` (2MB 안팎) | 서버가 켜질 때 없으면 뒤에서 한 번 모음 | 상품 ID → 아마존 CDN 대표 이미지 주소, 가격(달러) (Amazon Reviews 2023 메타에서). 가격이 없는 상품은 분류별 중간값을 예상가로. 사진 파일은 저장하지 않음 |
| 모델 번들 | `~/Downloads/export_supplement_v2` | 학습 파트가 내보냄 | 상품·사용자 벡터, 상품 이름, KG 속성, 산 상품 |
| 텍스트 벡터 | `~/Downloads/export_supplement_v2_text`, `_text_user` | 학습 파트가 내보냄 | 상품·사용자 프로필 글의 투영 벡터 |
| 후처리 표 | `~/Downloads/submission_supplement_v2/reference` | KG 파트 | 성분 사전, 건강 목표, 알레르기, DSLD 라벨, 식약처 주의사항 |

**눈으로 확인하기:** 서버와 웹앱을 켜고 http://localhost:8201/admin/data (로컬로 켰으면 3000) (마이페이지·로그인 화면 아래 '(개발용) 데이터·DB 보기').
지금 쓰는 폴더와 modelVersion, DB 두 개의 표와 행 수가 나오고, 표를 누르면 행을 50개씩 보고 찾을 수 있습니다.
API 로는 `GET /admin/overview`, `GET /admin/db/{service|amazon}/{표}?q=&offset=`.
개발용(`DEV_LOGIN=1`)에서만 열리고 비밀번호·토큰 해시는 가립니다. 회원 정보가 보이므로 운영에서는 `DEV_LOGIN=0`.

터미널에서 보려면: `sqlite3 api/data/service.db ".tables"`, `sqlite3 api/data/amazon/reviews.sqlite "SELECT * FROM item_stats ORDER BY n DESC LIMIT 5"`.

### 리뷰 DB는 어떻게 생기나

서버가 켜질 때 `reviews.sqlite` 가 없거나, 지금 번들과 다른 번들(modelVersion)로 만든 것이면 원본
`interactions.jsonl` 을 찾아 다시 만듭니다 (1.5GB, 몇 분. 서버 터미널에 진행이 찍힘). 찾는 곳은 `AMAZON_RAW`,
없으면 `~/Downloads/supplement-kg-v2/data/supplement_v2/raw/`, `.../data/supplement/raw/`,
`~/Downloads/supplement_submission_v1/data/supplement/raw/` 순서. 코드: `api/app/amazon_build.py`.

- 번들 상품(`item_ids.txt`)의 리뷰만 남깁니다 (누가 썼든). 상품 카드·상세의 리뷰 수와 평점이 여기서 나옵니다.
- 학습 데이터 사용자 중 무작위 3명을 골라 `demo_users.json` 에 적고, 서버가 그 3명을 회원 DB에 회원으로 만듭니다
  (`app/seed.py`: 주문·리뷰·영양제함·관심). 그 3명의 리뷰는 회원 DB 쪽이 기준이라 리뷰 DB 목록·개수에서는 뺍니다.
- 리뷰 본문은 복사하지 않습니다 (번들 상품 리뷰 약 360만 개, 본문까지 넣으면 1GB 가 넘어 디스크가 찼음).
  DB 에는 원본 파일 속 위치(바이트)만 두고, 리뷰 목록을 보여 줄 때 그 줄만 읽습니다. 그래서 **원본 파일을 지우면
  본문이 안 보입니다** (별점·개수는 그대로). 옮기면 서버가 다음에 켜질 때 새 위치로 다시 만듭니다.
- 만들기 전에 디스크 여유를 확인합니다. 모자라면 서버는 리뷰 없이 켜지고, 터미널에 필요한 크기를 알려 줍니다.
- 원본에는 '구매 인증'·'도움이 됨' 값이 없습니다 (화면에 안 나옴, 정렬은 최신순·별점순).

# 회원 DB 설계

추천 서버(`api/`)와 같은 FastAPI 안에 있습니다. 개발은 SQLite(`api/data/service.db`, 서버를 켜면 자동 생성),
운영은 `DATABASE_URL` 만 바꿔 PostgreSQL 로 옮깁니다. 코드: `api/app/models.py`.

## 원칙

1. **상품은 DB에 없다.** 상품 정보는 SPiKE 번들(`items.csv`, `kg.csv`)이 기준이고, DB에는 `item_id` 만 저장한다.
   모델과 ID가 어긋나지 않게 하기 위해서다. 가격·재고가 생기면 그때 `products` 테이블을 더한다.
2. **회원 정보는 지식 그래프·학습 데이터에 넣지 않는다.** 추천 후처리 규칙(알레르기, 임신, 영양제함)에서만 읽는다.
   학습에 넘기는 것은 주문 기록뿐이다 (`tools/export_interactions.py`, 회원 ID는 `svc_` 접두어).
3. **건강 정보는 민감정보.** `health_profiles` 는 별도 동의가 있을 때만 행이 있고, 동의를 끄면 행을 지운다.
   동의 일시와 동의서 버전을 함께 남긴다.
4. **탈퇴하면 모두 지운다.** 모든 회원 테이블이 `users.id` 에 `ON DELETE CASCADE` 로 묶여 있다.
5. **비밀번호·토큰 원문은 저장하지 않는다.** 비밀번호는 scrypt 해시, 로그인 토큰은 sha256 해시만 저장.

## 테이블

```mermaid
erDiagram
  users ||--o{ auth_identities : "로그인 수단"
  users ||--o{ sessions : "로그인 토큰"
  users ||--o| health_profiles : "건강 정보(동의 시)"
  users ||--o{ user_goals : "건강 목표"
  users ||--o{ cabinet_items : "영양제함"
  users ||--o{ cabinet_ingredients : "성분만 입력"
  users ||--o{ wishlist_items : "관심"
  users ||--o{ cart_items : "장바구니"
  users ||--o{ orders : "주문"
  orders ||--|{ order_items : ""
  users ||--o{ reviews : "리뷰"
```

| 테이블 | 키 | 주요 컬럼 | 비고 |
|---|---|---|---|
| `users` | id | name, email, sex, birth_date, terms_agreed_at, model_user_id | 가입 화면을 다 낸 사람만 있다 (terms_agreed_at = 필수 약관 동의 시각). email 은 연락용. model_user_id: 재학습 뒤 SPiKE 사용자 ID와 연결 |
| `auth_identities` | id, (provider, provider_user_id) 유일 | provider(email·kakao·naver·google), password_hash | 한 회원이 여러 로그인 수단 연결 가능 |
| `sessions` | token_hash | user_id, expires_at | 30일 |
| `health_profiles` | user_id | consent_at, consent_version, allergens(JSON), pregnancy, vegan, on_medication | 동의 철회 시 삭제 |
| `user_goals` | (user_id, goal_id) | | goal_id = health_goals.csv, 최대 3개 |
| `cabinet_items` | (user_id, item_id) | started_at, days_per_pack, reorder_alert, source | 추천에서 '산 상품'처럼 쓰임 (요청서 기타 1-2) |
| `cabinet_ingredients` | (user_id, ingredient_id) | | 제품 없이 성분만 입력 |
| `wishlist_items` | (user_id, item_id) | added_at | |
| `cart_items` | (user_id, item_id) | qty(1~99) | 추천에서 '산 상품'처럼 쓰임 (기타 1-8) |
| `orders` / `order_items` | id / (order_id, item_id) | status(결제완료·배송중·배송완료·취소), 받는 분·연락처·주소·요청 사항, 배송 시작·완료·취소 시각 / qty, unit_price | 배송지는 주문할 때 값을 그대로 남김. 재학습용 interactions 원본 (취소 제외) |
| `addresses` | user_id | recipient, phone, zipcode, address1, address2 | 기본 배송지. 가입 때가 아니라 첫 주문 때 저장 |
| `reviews` | id, (user_id, item_id) 유일 | rating(1~5), text | **배송완료 주문에 있는 상품만** 쓸 수 있음. 작성자 이름은 가려서 보여 줌(김*은) |
| `oauth_states` | state | provider, next_path, created_at | 소셜 로그인 왕복 중 10분만 쓰는 일회용 값 (위조 요청 방지) |
| `signup_tickets` | token_hash | provider, provider_user_id, name, next_path, expires_at | 간편로그인으로 처음 온 사람의 가입 대기표. **회원 아님**, 30분 뒤 무효, 가입하면 지워짐 |
| `alembic_version` | version_num | | Alembic 이 관리: 이 DB가 몇 번째 구조까지 올라왔는지 |

## API

| 메서드 | 경로 | 하는 일 |
|---|---|---|
| POST | `/auth/signup` | 가입 (약관 동의 + 기본 정보 + 유의사항을 한 번에). 이메일 가입은 email+password, 간편로그인 첫 가입은 ticket+연락용 email |
| GET · DELETE | `/auth/signup/{ticket}` | 가입 대기표 확인(제공자·이름) / 가입하지 않기 |
| POST | `/auth/link` | 로그인한 회원에게 처음 쓰는 간편로그인 연결 ("이미 가입했어요") |
| POST | `/auth/email/login` | 이메일 로그인 → 토큰 |
| GET | `/auth/providers` | 어느 소셜 로그인 키가 설정됐는지 |
| GET | `/auth/{kakao,naver,google}/start` → `/callback` | 실제 소셜 로그인 (OAuth 2.0 인가 코드) |
| POST | `/auth/dev/{kakao,naver,google}` | 개발용 소셜 로그인 (키가 없을 때, 운영: `DEV_LOGIN=0`) |
| POST | `/auth/logout` | 토큰 폐기 |
| GET / PATCH / DELETE | `/me` | 회원 정보 / 고치기 / 탈퇴 |
| PUT | `/me/health` | 건강 정보 저장 (`consent:false` 면 삭제) |
| PUT | `/me/goals` | 건강 목표 |
| GET · PUT · DELETE | `/me/cabinet[/{item_id}]` | 영양제함 (한 통 일수, 재구매 알림) |
| PUT · DELETE | `/me/cabinet-ingredients/{ingredient_id}` | 성분만 입력 |
| GET · PUT · DELETE | `/me/wishlist[/{item_id}]` | 관심 |
| GET · PUT · DELETE | `/me/cart[/{item_id}]` | 장바구니 |
| GET · POST | `/me/orders` | 주문 내역 / 장바구니로 주문 (배송지 필수, 기본 배송지 저장·영양제함에 넣기 선택) |
| GET | `/me/orders/{id}` | 주문 상세 |
| POST | `/me/orders/{id}/cancel` · `/confirm` · `/reorder` | 취소(결제완료일 때만) · 받았어요(→배송완료, 후기 가능) · 다시 담기 |
| POST | `/me/orders/{id}/ship` | (개발용, DEV_LOGIN=1) 배송 시작 흉내 |
| GET · PUT | `/me/address` | 기본 배송지 |
| GET | `/me/reviewable`, `/me/reviews` | 후기 쓸 상품 / 내가 쓴 후기 |
| GET | `/items/{id}/review-status` | 이 상품 후기를 쓸 수 있는지 (login·not_delivered·already·ok) |
| GET · POST · PUT · DELETE | `/items/{id}/reviews[/{review_id}]` | 리뷰 (쓰기·고치기·지우기는 본인만) |

추천 API(`/recommend`, `/items/{id}/context`, `/cart/check`, `/wishlist/comments`, `/agent/chat`)는
로그인 토큰이 있으면 DB의 프로필·영양제함·장바구니·관심을 쓰고, 없으면 요청 본문의 profile 을 쓴다.

## PostgreSQL 로 옮길 때

```bash
pip install "psycopg[binary]"
DATABASE_URL=postgresql+psycopg://user:pass@host:5432/supplement uvicorn app.main:app
```

서버가 켜질 때 `alembic upgrade head` 를 자동으로 실행해 표를 만들거나 최신 구조로 올립니다. 구조를 바꾸는 법은 README '마이그레이션'.

## 소셜 로그인

`api/app/oauth.py`. 카카오·네이버·구글 모두 OAuth 2.0 인가 코드 방식이고, 받은 사용자 고유번호를
`auth_identities(provider, provider_user_id)` 로 찾아 가입한 회원이면 로그인한다.
처음이면 **회원을 만들지 않고** 가입 대기표(`signup_tickets`)만 준다. 웹앱이 확인 창을 띄운다.

1. "이 카카오 계정은 아직 회원이 아니에요"
   - [새로 가입하기] → 가입 화면 (이메일·이름·성별·생년월일·유의사항·필수 약관) → `/auth/signup` → 이때 회원 생성 + 로그인
   - [이미 가입했어요 · 기존 계정에 연결] → 기존 계정으로 로그인 → `/auth/link` 로 카카오를 그 계정에 연결
   - [가입하지 않기] → 대기표 삭제
2. 중간에 나가면 아무것도 저장되지 않고, 대기표는 30분 뒤 무효.
3. 같은 이메일로 이미 이메일 가입한 사람이 간편로그인으로 새로 가입하려 하면 409 로 "연결하세요"를 안내한다.

키 등록은 README '소셜 로그인 설정'.
