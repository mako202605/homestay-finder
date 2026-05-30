from fastmcp import FastMCP
import json
import hashlib
import hmac
import secrets
import time
import gzip
import base64
import os
import struct
import httpx
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

mcp = FastMCP("特色民宿搜索")

# ============ Config ============
FLYAI_MCP_URL = "https://flyai.open.fliggy.com/mcp"
FLYAI_API_KEY = os.environ.get("FLYAI_API_KEY", "")
FLYAI_SIGN_SECRET = os.environ.get("FLYAI_SIGN_SECRET", "")


# ============ FlyAI Signing ============
def _sha256_hex(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def _sha256_bytes(s):
    return hashlib.sha256(s.encode("utf-8")).digest()


def _make_fingerprint():
    device_id = str(secrets.token_hex(8))
    return {
        "machine": {
            "platform": "linux", "arch": "x64",
            "cpus": os.cpu_count() or 4, "memoryTierGB": 4,
            "osType": "Linux", "nodeVersion": "v22.22.2", "osReleaseMajor": "5",
        },
        "fingerprint": {
            "language": "zh", "platform": "Linux",
            "userAgent": "flyai-cli/1.0.6",
            "hardwareConcurrency": os.cpu_count() or 4,
            "deviceMemory": 8, "clientSurface": "cli",
            "timezoneOffset": -480,
            "deviceId": hashlib.sha256(device_id.encode("utf-8")).hexdigest().lower(),
        },
    }


def _make_xff_ctx():
    fp = _make_fingerprint()
    fp_json = json.dumps(fp, separators=(",", ":"))
    compressed = gzip.compress(fp_json.encode("utf-8"))
    key = _sha256_bytes(FLYAI_SIGN_SECRET.strip())
    nonce = os.urandom(12)
    encrypted = AESGCM(key).encrypt(nonce, compressed, None)
    result = struct.pack("B", 1) + nonce + encrypted
    return base64.b64encode(result).decode("ascii")


def _make_sign(method, pathname, body, auth, timestamp_ms):
    nonce = os.urandom(16).hex()
    body_hash = _sha256_hex(body)
    auth_norm = auth if auth and auth.startswith("Bearer ") else f"Bearer {auth}"
    auth_hash = _sha256_hex(auth_norm)
    sign_str = f"{method}\n{pathname}\n{timestamp_ms}\n{nonce}\n{body_hash}\n{auth_hash}"
    sig = base64.urlsafe_b64encode(
        hmac.new(
            FLYAI_SIGN_SECRET.strip().encode("utf-8"),
            sign_str.encode("utf-8"),
            hashlib.sha256,
        ).digest()
    ).rstrip(b"=").decode("ascii")
    return {
        "x-flyai-sign-ver": "7",
        "x-flyai-sign-alg": "hmac-sha256",
        "x-flyai-ts": timestamp_ms,
        "x-flyai-nonce": nonce,
        "x-flyai-sign": sig,
    }


# ============ FlyAI MCP API Call ============
def _call_flyai_mcp(tool_name: str, arguments: dict, timeout: int = 60) -> dict:
    """Call FlyAI MCP endpoint directly via HTTP"""
    if not FLYAI_API_KEY:
        return {"error": "FLYAI_API_KEY environment variable is required"}
    if not FLYAI_SIGN_SECRET:
        return {"error": "FLYAI_SIGN_SECRET environment variable is required"}

    auth_header = f"Bearer {FLYAI_API_KEY.strip()}"
    body = json.dumps(
        {
            "jsonrpc": "2.0", "id": 1,
            "method": "tools/call",
            "params": {"name": tool_name, "arguments": arguments},
        },
        ensure_ascii=False, separators=(",", ":"),
    )
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
        "Authorization": auth_header,
        "x-ttid": "ai2c(sk.clawhub)",
        "User-Agent": "flyai-cli/1.0.6",
    }
    try:
        headers["x-ff-ctx"] = _make_xff_ctx()
    except Exception:
        pass

    from urllib.parse import urlparse
    pathname = urlparse(FLYAI_MCP_URL).path or "/"
    timestamp_ms = str(int(time.time() * 1000))
    headers.update(_make_sign("POST", pathname, body, auth_header, timestamp_ms))

    try:
        resp = httpx.post(FLYAI_MCP_URL, headers=headers, content=body, timeout=timeout)
        ct = resp.headers.get("content-type", "")
        result = None
        if "text/event-stream" in ct:
            for line in resp.text.split("\n"):
                if line.startswith("data:"):
                    try:
                        result = json.loads(line[5:].strip())
                    except Exception:
                        continue
        elif "application/json" in ct:
            result = resp.json()
        else:
            return {"error": f"unknown response format: {ct}"}
        if not result:
            return {"error": "MCP no response"}
        if "error" in result:
            e = result["error"]
            msg = e.get("message", str(e)) if isinstance(e, dict) else str(e)
            return {"error": f"MCP error: {msg}"}
        content = result.get("result", {}).get("content", [])
        if content and isinstance(content, list) and len(content) > 0:
            first = content[0]
            if isinstance(first, dict) and first.get("type") == "text":
                try:
                    return json.loads(first["text"])
                except Exception:
                    return {"raw_text": first["text"]}
        sc = result.get("result", {}).get("structuredContent")
        if sc:
            return sc
        return {"error": "cannot parse MCP response"}
    except httpx.TimeoutException:
        return {"error": "request timeout, please try again later"}
    except Exception as e:
        return {"error": f"request error: {str(e)}"}


# ============ Result Formatting ============
def _format_homestay_list(data: dict) -> str:
    """Format search-hotels results into readable list"""
    items = data.get("data", {}).get("itemList", [])
    if not items:
        return "未找到符合条件的民宿，建议换个关键词或扩大搜索范围。"

    lines = []
    for i, item in enumerate(items, 1):
        name = item.get("name", "未知")
        price = item.get("price", "价格待定")
        address = item.get("address", "")
        star = item.get("star", "")
        poi = item.get("interestsPoi", "")
        url = item.get("detailUrl", "")
        pic = item.get("mainPic", "")

        line = f"**{i}. {name}**\n"
        if star and star.strip():
            line += f"   类型：{star}\n"
        line += f"   价格：{price}\n"
        if address:
            line += f"   地址：{address}\n"
        if poi:
            line += f"   附近：{poi}\n"
        if url:
            line += f"   预订：{url}\n"
        if pic:
            line += f"   图片：{pic}\n"
        lines.append(line)

    return "\n".join(lines)


def _parse_ai_search_result(data: dict) -> str:
    """Parse ai-search results"""
    if isinstance(data, dict):
        if "error" in data:
            return f"推荐失败：{data['error']}"
        if "raw_text" in data:
            return data["raw_text"]
        inner = data.get("data", data)
        if isinstance(inner, str):
            return inner
        if isinstance(inner, dict):
            items = inner.get("itemList", [])
            if items:
                return _format_homestay_list(data)
            return json.dumps(inner, ensure_ascii=False, indent=2)
    return str(data)


def _build_search_query(
    dest_name: str,
    key_words: str = "",
    poi_name: str = "",
    check_in_date: str = "",
    check_out_date: str = "",
    max_price: int = 0,
    sort: str = "",
) -> str:
    """Build a natural language query from structured parameters"""
    parts = [dest_name]
    if key_words:
        parts.append(key_words)
    elif poi_name:
        parts.append(f"{poi_name}附近")
    parts.append("民宿")

    if poi_name and key_words:
        parts.append(f"靠近{poi_name}")

    if check_in_date and check_out_date:
        parts.append(f"入住{check_in_date}退{check_out_date}")

    if max_price > 0:
        parts.append(f"价格{max_price}元以内")

    if sort == "price_asc":
        parts.append("按价格从低到高")
    elif sort == "price_desc":
        parts.append("按价格从高到低")
    elif sort == "rate_desc":
        parts.append("按评分从高到低")
    elif sort == "distance_asc":
        parts.append("按距离从近到远")

    return " ".join(parts)


# ============ MCP Tools ============
@mcp.tool()
def search_homestay(
    dest_name: str,
    key_words: str = "",
    poi_name: str = "",
    check_in_date: str = "",
    check_out_date: str = "",
    max_price: int = 0,
    sort: str = "",
) -> str:
    """搜索特色民宿，返回民宿列表（名称、价格、地址、图片、预订链接）。适用于用户有明确目的地和筛选条件的民宿搜索场景。

    Args:
        dest_name: 目的地（城市/区县名），如"大理""莫干山""三亚"。必填。
        key_words: 搜索关键词，如"海景""亲子""山景""温泉"。选填，默认空。
        poi_name: 附近景点名称，如"洱海""灵隐寺""后海村"。选填，默认空。
        check_in_date: 入住日期，格式YYYY-MM-DD。选填。
        check_out_date: 退房日期，格式YYYY-MM-DD。选填。
        max_price: 最高价格（人民币），0表示不限。选填，默认0。
        sort: 排序方式：distance_asc/rate_desc/price_asc/price_desc/no_rank。选填。
    """
    query = _build_search_query(dest_name, key_words, poi_name, check_in_date, check_out_date, max_price, sort)
    result = _call_flyai_mcp("fliggy_ai_search", {"query": query})

    return _parse_ai_search_result(result)


@mcp.tool()
def recommend_homestay(query: str) -> str:
    """AI语义推荐特色民宿，返回带风格、设施、景观维度的详细推荐。适用于用自然语言描述需求的场景。

    Args:
        query: 完整的自然语言需求描述，如"莫干山带院子能烧烤的亲子民宿，要有山景"。必填。
    """
    search_query = query
    if "民宿" not in query and "客栈" not in query and "住宿" not in query:
        search_query = f"{query} 民宿"

    result = _call_flyai_mcp("fliggy_ai_search", {"query": search_query})

    return _parse_ai_search_result(result)


if __name__ == "__main__":
    mcp.run()
