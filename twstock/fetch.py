"""
共用 HTTP 請求：依網站節流 + 封鎖偵測 + 退避重試。

證交所/櫃買/公開資訊觀測站對短時間大量請求會封鎖 IP，封鎖時回傳的通常是
HTML 錯誤頁或 403/429，而不是 JSON。這裡把它和「休市沒資料」明確區分：
封鎖 → 退避重試，仍失敗就丟 FetchError，呼叫端不可寫入半套資料。
"""
import re
import ssl
import time
from decimal import InvalidOperation
from urllib.parse import urlparse

import certifi
import requests
import requests.adapters
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


class FetchError(Exception):
    """抓取失敗（被封鎖、網路錯誤）；與「休市沒資料」區分。"""


class SchemaError(Exception):
    """官方回應有資料，但欄位與預期不符（改版）；只影響該資料集，主機本身沒問題。"""


# ─── SSL：證交所/櫃買憑證不符合 Python 3.13 的嚴格檢查 ─────────
def _build_ssl_context() -> ssl.SSLContext:
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.load_verify_locations(certifi.where())
    ctx.verify_flags &= ~ssl.VERIFY_X509_STRICT
    if hasattr(ssl, "OP_LEGACY_SERVER_CONNECT"):
        ctx.options |= ssl.OP_LEGACY_SERVER_CONNECT
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    # 2026-11-30 起 mopsov 只接受 TLS 1.2 的 AES256-GCM-SHA384（RSA 金鑰交換）；保留預設清單並放在最後，其他網站不受影響
    ctx.set_ciphers(":".join(c["name"] for c in ctx.get_ciphers() if not c["name"].startswith("TLS_")) + ":AES256-GCM-SHA384")
    return ctx


class _TLSAdapter(requests.adapters.HTTPAdapter):
    def __init__(self, **kwargs):
        self.ssl_context = _build_ssl_context()
        super().__init__(**kwargs)

    def init_poolmanager(self, *args, **kwargs):
        kwargs["ssl_context"] = self.ssl_context
        super().init_poolmanager(*args, **kwargs)

    def proxy_manager_for(self, proxy, **proxy_kwargs):
        proxy_kwargs["ssl_context"] = self.ssl_context
        return super().proxy_manager_for(proxy, **proxy_kwargs)


_SESSION = requests.Session()
_SESSION.mount("https://", _TLSAdapter())
_SESSION.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "zh-TW,zh;q=0.9",
})

# 同一主機兩次請求的最短間隔（秒）
MIN_INTERVAL = {
    "www.twse.com.tw":     3.5,   # 證交所限制最嚴，約 5 秒 3 次以上就可能被封
    "www.tpex.org.tw":     3.0,
    "openapi.twse.com.tw": 1.0,
    "mopsov.twse.com.tw":  3.0,
    "mops.twse.com.tw":    3.0,   # 第 54 輪：公開資訊觀測站依日期查詢重大訊息
    "www.taifex.com.tw":   3.0,
    "openapi.taifex.com.tw": 1.0,  # 第 237 輪：期交所官方 OpenAPI
    "ic.tpex.org.tw":      2.0,
    "www.ezmoney.com.tw":  3.0,   # 統一投信（主動型 ETF 持股）
    "www.capitalfund.com.tw": 3.0,  # 群益投信（主動型 ETF 持股，第 7 輪）
    "www.fhtrust.com.tw": 3.0,   # 復華投信（主動型 ETF 持股，第 103 輪）
}
DEFAULT_INTERVAL = 3.0
RETRY_BACKOFF = (30, 60, 120)   # 失敗後依序等待秒數，用完仍失敗就放棄
_last_request: dict = {}
_requests = 0                   # 本次執行的請求次數（寫入執行紀錄）
_dead_hosts: set = set()        # 本次執行已重試用盡的主機，不再請求（避免延長封鎖、每個資料集都等 3.5 分鐘）
_offline = 0                    # 第 180 輪：1 = 上一個主機因連不上而重試用盡，下一個主機只重試一次；2 = 兩個主機都連不上，當作網路斷了，之後不再等待。任何一次有回應就歸 0


def offline() -> bool:
    """第 183 輪 U183-A2：這次執行認定連不上網路（_offline = 2），收集最後一行直接說明。"""
    return _offline == 2


def request_count() -> int:
    return _requests


def request(method: str, url: str, expect_json: bool = True, isolated: bool = False, **kwargs):
    """isolated=True：附屬查詢（例如休市表），失敗不重試、不標記主機，不可拖累同主機的行情收集。"""
    global _requests, _offline
    host = urlparse(url).hostname
    if host in _dead_hosts:
        raise FetchError(f"{host} 本次執行已連續失敗，不再請求")
    last_err = None
    backoff = () if isolated else RETRY_BACKOFF
    for attempt in range(len(backoff) + 1):
        wait = MIN_INTERVAL.get(host, DEFAULT_INTERVAL) - (time.monotonic() - _last_request.get(host, 0))
        if wait > 0:
            time.sleep(wait)
        _last_request[host] = time.monotonic()
        _requests += 1
        try:
            resp = _SESSION.request(method, url, timeout=30, **kwargs)
            _offline = 0
            if any(str(getattr(r, "url", "")).startswith("http:") for r in (resp, *(getattr(resp, "history", None) or ()))):      # 第 251 輪 A251-5（R1349）：被轉到沒有加密的網址，內容可能被改過
                raise FetchError("被轉到 http 網址，不收")
            if resp.status_code in (403, 429) or resp.status_code >= 500:
                raise FetchError(f"HTTP {resp.status_code}（可能被限流）")
            resp.raise_for_status()
            return resp.json() if expect_json else resp   # 封鎖頁是 HTML → json() 會丟 ValueError
        except (requests.RequestException, ValueError, FetchError) as e:
            last_err = e
            unreachable = isinstance(e, requests.ConnectionError) and not isinstance(e, requests.exceptions.SSLError)
            if unreachable and not isolated and _offline > (attempt == 0):
                _offline = 2
                _dead_hosts.add(host)
                raise FetchError(f"連不上網路（{host} 也沒有回應），請確認網路後再跑")
            if attempt < len(backoff):
                pause = backoff[attempt]
                print(f"  ⏳ {host} 請求失敗（{e}），{pause} 秒後重試 [{attempt + 1}/{len(backoff)}]")
                time.sleep(pause)
    if not isolated:
        _dead_hosts.add(host)
        _offline = int(unreachable)
    if isolated:            # 第 24 輪 F24-7c：附屬查詢不重試，失敗不代表被封鎖
        raise FetchError(f"{host} 附屬查詢失敗（不重試，收集繼續）：{last_err}")
    why = "連不上（網路中斷或對方暫停服務），請確認網路後再跑" if unreachable else "可能已被封鎖，請隔 30 分鐘以上再跑"
    if "http 網址" in str(last_err):        # QA252-2
        why = "官方網站轉到沒有加密的網址，資料沒有寫入；隔天仍這樣就要檢查網址"
    raise FetchError(f"{host} 連續失敗，{why}：{last_err}")


# ─── 資料清理 ─────────────────────────────────────────────
def clean_number(val, cast=float):
    """清理數字字串（去除逗號、空白、+ 號）；無法解析回傳 None。"""
    if val is None:
        return None
    try:
        cleaned = str(val).replace(",", "").replace(" ", "").replace("+", "").strip()
        if cleaned in ("--", "-", "", "N/A", "---"):
            return None
        return cast(cleaned)
    except (ValueError, InvalidOperation):
        return None


def is_valid_stock_code(code: str) -> bool:
    """
    只保留上市/上櫃一般公司股票：4~5 碼純數字，且不以 00（上市 ETF）/ 06（上櫃 ETF）開頭。
    權證（6 碼以上）、債券 ETF（英數混合）、指數都會被排除。
    """
    code = code.strip()
    return code.isdigit() and 4 <= len(code) <= 5 and not code.startswith(("00", "06"))


ETF_CODE = re.compile(r"00\d{2,4}[A-Z]?")


def is_etf_code(code: str) -> bool:
    """
    ETF：00 開頭、4～6 碼，數字後最多一個英文字尾（0050、00878、006201、00406A、00679B、00631L、00632R、00635U）。
    ETN（02 開頭）、受益證券（01 開頭）、TDR（91 開頭）、特別股（4 碼＋英文）、權證（7 開頭 6 碼）都不是。
    """
    code = code.strip()
    return len(code) <= 6 and ETF_CODE.fullmatch(code) is not None
