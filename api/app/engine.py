"""The loaded model bundle, reference tables and recommender, shared by the routers.

Startup checks (bundle.BundleMismatch stops the server with a message that says which folder is wrong):
  - the bundle's vectors and ids are the files its manifest names (sha256)
  - the text vector folders, when used, are from the same training run (manifest modelVersion)
"""

import logging
import sqlite3

from . import config
from .amazon_build import NotEnoughDisk, build, built_for
from .bundle import check_bundle_files, check_text_user, load_bundle, load_text_items
from .reference import load_reference
from .agent_tools import Doses
from .images import ItemImages
from .reviews import load_reviews
from .service import Recommender
from .spike import make_clients
from .chat_claude import Helper

log = logging.getLogger("uvicorn.error")

ref = load_reference(config.REFERENCE_DIR)
bundle = load_bundle(config.BUNDLE_DIR, ref)
check_bundle_files(bundle)
if config.TEXT_ITEM_DIR:
    bundle.item_text = load_text_items(config.TEXT_ITEM_DIR, bundle)
if config.TEXT_USER_DIR:
    check_text_user(config.TEXT_USER_DIR, bundle)
if (config.AMAZON_RAW and config.BUNDLE_DIR != config.DEMO_BUNDLE_DIR
        and built_for(config.AMAZON_DIR, config.AMAZON_RAW) != bundle.manifest.get("modelVersion")):
    try:                                  # 처음 한 번, 번들이나 원본 파일이 바뀌었을 때 (몇 분)
        build([config.AMAZON_RAW], config.BUNDLE_DIR, config.AMAZON_DIR, log=log.warning)
    except (OSError, sqlite3.Error, ValueError, NotEnoughDisk) as e:   # 디스크 부족 등: 리뷰 없이 켠다
        log.error("아마존 리뷰 DB를 만들지 못했습니다: %s. 리뷰 없이 켭니다 (디스크를 비우고 서버를 다시 켜면 다시 만듭니다)", e)
reviews = load_reviews(config.AMAZON_DIR, bundle)
images = ItemImages(config.AMAZON_DIR / "item_meta.csv", bundle, config.USD_KRW)
if config.AMAZON_META and config.BUNDLE_DIR != config.DEMO_BUNDLE_DIR:
    images.fetch_in_background(config.AMAZON_META, [it.id for it in bundle.items])   # 파일이 없을 때만, 뒤에서
mcp, spike_agent = make_clients()          # SPiKE MCP 서버 (추천 목록), 추천 에이전트 (도우미의 ask_spike)
rec = Recommender(bundle, ref, reviews, images, spike=mcp)
doses = Doses(config.REFERENCE_DIR)        # DSLD 라벨 함량 + 식약처 1일 섭취량 상한 (도우미 섭취량 점검)
helper = Helper(rec, doses, spike_agent)   # AI 영양 도우미 (사이트의 Claude). 쓸 수 없으면 규칙 도우미가 답한다

log.info("AI 영양 도우미: %s", f"Claude ({helper.model})" if helper.ready() else "규칙 도우미 (ANTHROPIC_API_KEY 없음)")
log.info("bundle %s (%s): %d items, %d users; text vectors: item=%s user=%s; dataset reviews: %s; images: %s",
         bundle.manifest.get("modelVersion"), config.BUNDLE_DIR, len(bundle.items), len(bundle.user_row),
         bool(config.TEXT_ITEM_DIR), bool(config.TEXT_USER_DIR), reviews.summary(), images.summary())
