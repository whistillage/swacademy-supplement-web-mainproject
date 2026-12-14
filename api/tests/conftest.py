import os
import tempfile
from pathlib import Path

# 테스트는 임시 SQLite DB 를 쓴다 (app 을 import 하기 전에 정해야 한다)
_tmp = Path(tempfile.mkdtemp())
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp / 'test.db'}"
os.environ.setdefault("DEV_LOGIN", "1")

# 규칙 테스트(test_rules.py 등)는 데모 번들의 '기대 결과 예시'로 확인한다. 실제 번들은 test_real_bundle.py 가
# 따로 읽는다 (REAL_BUNDLE_DIR, 없으면 api/data/bundle).
_api = Path(__file__).resolve().parents[1]
os.environ["BUNDLE_DIR"] = str(_api / "data" / "demo_bundle")
os.environ["TEXT_ITEM_DIR"] = ""
os.environ["TEXT_USER_DIR"] = ""
os.environ["AMAZON_DIR"] = str(_tmp / "no_amazon")
os.environ["AMAZON_RAW"] = ""
os.environ["AMAZON_META"] = ""
