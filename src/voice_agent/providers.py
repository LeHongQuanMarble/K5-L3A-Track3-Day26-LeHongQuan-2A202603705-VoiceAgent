"""Điểm chung cho provider tương thích OpenAI (OpenAI, OpenCode Go).

OpenCode Go là gói thuê bao cho model chat và embedding (không có STT/TTS). API giống OpenAI,
nhưng bắt buộc header ``x-opencode-session`` để định tuyến, thiếu sẽ bị HTTP 400.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
import uuid
from collections.abc import Callable
from typing import Any

OPENAI_BASE_URL = "https://api.openai.com/v1"
OPENCODE_BASE_URL = "https://opencode.ai/inference/go/openai/v1"

# Cloudflare phía OpenCode chặn User-Agent mặc định của urllib (HTTP 403, mã 1010).
USER_AGENT = "voice-agent-lab/0.1"

BASE_URLS = {"openai": OPENAI_BASE_URL, "opencode": OPENCODE_BASE_URL}

# Một mã phiên cho cả tiến trình, để các request cùng phiên được định tuyến chung.
_SESSION_ID = str(uuid.uuid4())

Post = Callable[[str, dict[str, str], dict[str, Any], float], dict[str, Any]]


def extra_headers(provider: str, base_url: str = "") -> dict[str, str]:
    """Header riêng của provider. Nhận diện theo tên provider hoặc theo địa chỉ."""
    if provider == "opencode" or "opencode.ai" in base_url:
        return {"x-opencode-session": _SESSION_ID}
    return {}


class ProviderError(RuntimeError):
    pass


def post_json(
    url: str, headers: dict[str, str], payload: dict[str, Any], timeout: float = 60.0
) -> dict[str, Any]:
    """POST JSON bằng thư viện chuẩn. Lỗi HTTP không kèm nội dung request (không lộ key)."""
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": USER_AGENT, **headers},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:200]
        raise ProviderError(f"HTTP {exc.code} từ {url}: {detail}") from exc
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise ProviderError(f"Không gọi được {url}: {exc.__class__.__name__}") from exc
