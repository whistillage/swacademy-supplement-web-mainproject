"""SPiKE 추천 서버 부르기 (표준 라이브러리만 사용, 「SPiKE 사이트 호출 안내서」)

  McpClient    SPiKE MCP 서버 (Streamable HTTP)의 도구. 추천 목록은 recommend 로 받는다 (service.py)
  AgentClient  SPiKE 추천 에이전트 (A2A 1.0, JSON-RPC SendMessage). AI 영양 도우미의 ask_spike (chat_claude.py)

부르는 법 자체는 spike_client.py (mySPiKE-serving 의 원본을 그대로 복사한 것, 고치지 않는다). 여기는 이 사이트의
것만: 도메인, 이름, 시간 제한, recommend 의 줄임, 키가 없을 때.

설정 (환경 변수, config.py): SPIKE_KEY (사이트 접근 키, git 에 올리지 않음. 비어 있으면 SPiKE 를 부르지 않음),
SPIKE_MCP_URL (기본 http://127.0.0.1:9301/mcp), SPIKE_AGENT_URL (기본 http://127.0.0.1:9302/).
닿지 않으면 SpikeDown, 도구가 거절하면 SpikeToolError (한국어 이유): 부르는 쪽이 사이트의 대체 목록으로 바꾼다.
"""
from __future__ import annotations

import logging

from . import config, spike_client
from .spike_client import AgentClient, AgentReply, SpikeDown, SpikeToolError  # noqa: F401  (this site's names)

log = logging.getLogger("uvicorn.error")
DOMAIN = "supplement"


class McpClient(spike_client.McpClient):
    """MCP 서버 (5초 안에 못 받으면 SpikeDown: 사이트의 인기 순 + 규칙으로)"""

    def __init__(self, url: str, key: str, timeout: float = 5.0):
        super().__init__(url, key, timeout, client_name="supplement-web")

    def recommend(self, **arguments) -> dict:
        return self.call("recommend", {"domain": DOMAIN, **arguments})


def make_clients() -> tuple[McpClient | None, AgentClient | None]:
    """키가 없으면 (None, None): 목록은 사이트의 인기 순 + 규칙, 도우미의 ask_spike 는 쓸 수 없다."""
    if not config.SPIKE_KEY:
        log.warning("SPIKE_KEY 가 없어 SPiKE 추천 서버를 부르지 않습니다 (목록은 사이트의 인기 순 + 규칙)")
        return None, None
    log.info("SPiKE: MCP %s, 추천 에이전트 %s, 키 %s…", config.SPIKE_MCP_URL, config.SPIKE_AGENT_URL,
             config.SPIKE_KEY[:9])
    return McpClient(config.SPIKE_MCP_URL, config.SPIKE_KEY), AgentClient(config.SPIKE_AGENT_URL, config.SPIKE_KEY)
