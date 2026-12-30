# 音乐MV FongMi 爬虫 v1.0.0（Rio，2026-12-06）
#‍​​‌‌​‌‌​​​‌‌​​‌‌​​‌‌​​‌‌​​‌‌​‌​​​​‌‌​​​​​​‌‌​‌‌​​​‌‌​​‌‌​​‌‌​​‌‌​​‌‌‌​​‌‍
import json
import re
import urllib.parse

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

BRAND = ""
TG = ""
DIRECTOR = ""
PLAY_FROM = "专线"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
SITE = "http://mv.176660.xyz"
API_PATH = "/api.php/tvbox"
TYPE_ID = "29"
TYPE_NAME = "音乐MV"
RECT = 1.78
TIMEOUT_MS = 15000


def format_remarks(brand="", meta=""):
    clean_meta = str(meta or "").strip()
    clean_meta = re.sub(r"[\r\n\t]+", " ", clean_meta).strip()
    if clean_meta and brand:
        return "%s | %s" % (brand, clean_meta)
    return clean_meta or brand


def clean_ep_name(name):
    return re.sub(r"[\$#]", "", str(name or "").strip())


def clean_text(text):
#‍​​‌‌​‌‌​​​‌‌​​‌‌​​‌‌​​‌‌​​‌‌​‌​​​​‌‌​​​​​​‌‌​‌‌​​​‌‌​​‌‌​​‌‌​​‌‌​​‌‌‌​​‌‍
    value = str(text or "")
    value = re.sub(r"<[^>]+>", " ", value)
    value = value.replace("导演", "")
    value = re.sub(r"[ \t]+", " ", value)
    return value.strip()


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteUrl = SITE
        self.options = {}

    def init(self, extend=""):
        self.options = {}
        if isinstance(extend, dict):
            self.options = extend
        elif isinstance(extend, str) and extend.strip():
            text = extend.strip()
            if text.startswith("http"):
                self.options = {
                    "host": text
                }
            else:
                try:
                    parsed = json.loads(text)
                except Exception:
                    parsed = {}
                if isinstance(parsed, dict):
                    self.options = parsed
        return None

    def isVideoFormat(self, url):
        if not url:
            return False
        path = urllib.parse.urlsplit(url).path.lower()
        exts = (
            ".m3u8",
            ".mp4",
            ".m4a",
            ".mp3",
            ".flv",
            ".mkv",
            ".ts",
            ".mpd"
        )
        return any(path.endswith(ext) for ext in exts)

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}

    def _host(self):
        if isinstance(self.options, dict):
            host = ""
            for key in ("host", "siteUrl", "web_url", "request_url", "api"):
                value = self.options.get(key)
                if value:
                    host = str(value).strip()
                    break
            if host.startswith("http"):
                if host.endswith(API_PATH):
                    host = host[: -len(API_PATH)]
                return host.rstrip("/")
        return SITE

    def _api(self, params):
        host = self._host()
        qs = urllib.parse.urlencode(params)
        url = "%s%s?%s" % (host, API_PATH, qs)
        headers = {
            "User-Agent": UA,
            "Referer": host + "/",
            "Accept": "application/json, text/plain, */*"
        }
        response = self.net.req(
            url,
            {
                "headers": headers,
                "timeout": TIMEOUT_MS,
                "buffer": 3
            }
        )
        if response.get("error"):
            raise RuntimeError("接口请求失败：%s" % response.get("error"))
#‍​​‌‌​‌‌​​​‌‌​​‌‌​​‌‌​​‌‌​​‌‌​‌​​​​‌‌​​​​​​‌‌​‌‌​​​‌‌​​‌‌​​‌‌​​‌‌​​‌‌‌​​‌‍
        code = response.get("code", 0)
        if code != 200:
            raise RuntimeError("接口请求失败 HTTP %s" % code)
        raw = response.get("content", b"")
        if isinstance(raw, bytes):
            text = raw.decode("utf-8", errors="ignore")
        else:
            text = str(raw or "")
        try:
            data = json.loads(text)
        except Exception:
            raise RuntimeError("接口返回不是有效 JSON")
        if not isinstance(data, dict):
            raise RuntimeError("接口返回异常")
        api_code = data.get("code")
        if api_code is not None and int(api_code) != 1:
            raise RuntimeError("接口返回异常：%s" % data.get("msg", ""))
        return data

    def _detail_map(self, ids):
        wanted = []
        for vid in ids:
            text = str(vid or "").strip()
            if text:
                wanted.append(text)
        found = {}
        if not wanted:
            return found
        data = self._api(
            {
                "ac": "detail",
                "ids": ",".join(wanted)
            }
        )
        for vod in data.get("list") or []:
            found[str(vod.get("vod_id"))] = vod
        return found

    def _detail_one(self, vid):
        found = self._detail_map([vid])
        return found.get(str(vid).strip())

    def _cards(self, data):
        vods = data.get("list") or []
        ids = []
        for vod in vods:
            ids.append(str(vod.get("vod_id")))
        pics = {}
        if ids:
            details = self._detail_map(ids)
            for vid in ids:
                vod = details.get(vid) or {}
                if vod.get("vod_pic"):
                    pics[vid] = vod.get("vod_pic")
        cards = []
        for vod in vods:
            vid = str(vod.get("vod_id"))
            meta = vod.get("vod_remarks") or ""
            if not meta:
                meta = str(vod.get("vod_time") or "")[:10]
            cards.append(
                {
                    "vod_id": vid,
                    "vod_name": vod.get("vod_name") or "",
                    "vod_pic": pics.get(vid, ""),
                    "vod_remarks": format_remarks(BRAND, meta),
                    "style": {
                        "type": "rect",
                        "ratio": RECT
                    }
                }
            )
        return cards

    def _page(self, data, pg):
        return {
            "list": self._cards(data),
            "page": int(pg),
            "pagecount": int(data.get("pagecount") or 1),
            "limit": int(data.get("limit") or 30),
            "total": int(data.get("total") or 0)
        }

    def homeContent(self, filter=False):
        return {
            "class": [
                {
                    "type_id": TYPE_ID,
                    "type_name": TYPE_NAME
                }
            ],
            "filters": {}
        }

    def homeVideoContent(self):
        data = self._api(
            {
                "ac": "list",
#‍​​‌‌​‌‌​​​‌‌​​‌‌​​‌‌​​‌‌​​‌‌​‌​​​​‌‌​​​​​​‌‌​‌‌​​​‌‌​​‌‌​​‌‌​​‌‌​​‌‌‌​​‌‍
                "pg": 1
            }
        )
        return {
            "list": self._cards(data)
        }

    def categoryContent(self, tid, pg, filter, extend):
        data = self._api(
            {
                "ac": "list",
                "t": str(tid),
                "pg": int(pg)
            }
        )
        return self._page(data, pg)

    def searchContent(self, key, quick, pg="1"):
        keyword = str(key or "").strip()
        if not keyword:
            return {
                "list": [],
                "page": int(pg),
                "pagecount": 1,
                "limit": 30,
                "total": 0
            }
        data = self._api(
            {
                "ac": "list",
                "wd": keyword,
                "pg": int(pg)
            }
        )
        return self._page(data, pg)

    def _build_vod(self, vod):
        vid = str(vod.get("vod_id"))
        title = vod.get("vod_name") or ""
        poster = vod.get("vod_pic") or ""
        froms = str(vod.get("vod_play_from") or "").split("$$$")
        urls = str(vod.get("vod_play_url") or "").split("$$$")
        play_from = []
        play_url = []
        for li in range(len(froms)):
            line_urls = urls[li] if li < len(urls) else ""
            if not line_urls:
                continue
            episodes = []
            parts = line_urls.split("#")
            for ei in range(len(parts)):
                seg = parts[ei]
                cut = seg.find("$")
                if cut < 0:
                    continue
                name = clean_ep_name(seg[:cut])
                if not name:
                    name = "第%d集" % (ei + 1)
                episodes.append("%s$mv@@%s@@%d@@%d" % (name, vid, li, ei))
            if episodes:
                if li == 0:
                    play_from.append(PLAY_FROM)
                else:
                    play_from.append("%s%d" % (PLAY_FROM, li + 1))
                play_url.append("#".join(episodes))
        brand_lines = [
            "━" * 28,
            "━" * 7
        ]
        body = clean_text(vod.get("vod_content"))
        if body:
            content_lines = brand_lines + [body]
        else:
            source = froms[0] if froms and froms[0] else "网络资源"
            content_lines = brand_lines + [
                "标题：" + title,
                "分类：" + TYPE_NAME,
                "片源：" + source,
                "编号：" + vid
            ]
        out = {
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": poster,
            "vod_bg": poster,
            "vod_background": poster,
            "vod_banner": poster,
            "type_name": TYPE_NAME,
            "vod_actor": TG,
            "vod_director": DIRECTOR,
            "vod_remarks": format_remarks(BRAND, TYPE_NAME),
            "vod_content": "\n".join(content_lines),
            "vod_play_from": "$$$".join(play_from),
            "vod_play_url": "$$$".join(play_url)
        }
#‍​​‌‌​‌‌​​​‌‌​​‌‌​​‌‌​​‌‌​​‌‌​‌​​​​‌‌​​​​​​‌‌​‌‌​​​‌‌​​‌‌​​‌‌​​‌‌​​‌‌‌​​‌‍
        score = vod.get("vod_score")
        if score:
            try:
                if float(score) > 0:
                    out["vod_score"] = str(score)
            except Exception:
                pass
        return out

    def _detail(self, video_id):
        vod = self._detail_one(video_id)
        if not vod:
            return {
                "list": []
            }
        return {
            "list": [
                self._build_vod(vod)
            ]
        }

    def detailContent(self, ids):
        if not ids:
            return {
                "list": []
            }
        try:
            responses = [self._detail(video_id) for video_id in ids]
        except Exception as err:
            return {
                "list": [],
                "msg": str(err)
            }
        for response in responses:
            if not response.get("list"):
                return {
                    "list": [],
                    "msg": "找不到该影片"
                }
        merged = []
        for response in responses:
            for item in response["list"]:
                merged.append(item)
        return {
            "list": merged
        }

    def playerContent(self, flag, id, vipFlags):
        pid = id[0] if isinstance(id, (list, tuple)) else id
        pid = str(pid or "").strip()
        if not pid:
            return {
                "parse": 0,
                "url": "",
                "msg": "缺少播放标识"
            }
        if pid.startswith("http"):
            return {
                "parse": 0,
                "url": pid,
                "header": {
                    "User-Agent": UA
                }
            }
        parts = pid.split("@@")
        if len(parts) != 4 or parts[0] != "mv":
            return {
                "parse": 0,
                "url": "",
                "msg": "播放标识无效"
            }
        try:
            vod = self._detail_one(parts[1])
        except Exception as err:
            return {
                "parse": 0,
                "url": "",
                "msg": "取址失败：%s" % err
            }
        if not vod:
            return {
                "parse": 0,
                "url": "",
                "msg": "作品不存在或已下架"
            }
        li = int(parts[2])
        ei = int(parts[3])
        urls = str(vod.get("vod_play_url") or "").split("$$$")
#‍​​‌‌​‌‌​​​‌‌​​‌‌​​‌‌​​‌‌​​‌‌​‌​​​​‌‌​​​​​​‌‌​‌‌​​​‌‌​​‌‌​​‌‌​​‌‌​​‌‌‌​​‌‍
        line_urls = urls[li] if li < len(urls) else ""
        segs = line_urls.split("#")
        seg = segs[ei] if ei < len(segs) else ""
        cut = seg.find("$")
        url = seg[cut + 1:] if cut >= 0 else ""
        if not url.startswith("http"):
            return {
                "parse": 0,
                "url": "",
                "msg": "未取到可播放地址"
            }
        return {
            "parse": 0,
            "url": url,
            "header": {
                "User-Agent": UA
            }
        }

    def action(self, action):
        return {
            "msg": "ok"
        }

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [
            404,
            "text/plain; charset=utf-8",
            "Proxy not configured",
            {}
        ]

# --- System Signature ---
#‍​​‌‌​‌‌​​​‌‌​​‌‌​​‌‌​​‌‌​​‌‌​‌​​​​‌‌​​​​​​‌‌​‌‌​​​‌‌​​‌‌​​‌‌​​‌‌​​‌‌‌​​‌‍


# --- 映盒适配层（2026-12-20 批量注入）：FongMi self.net/proxyUrl 兜底 ---
import threading as _yh_threading
import time as _yh_time
import json as _yh_json
from urllib.parse import urlencode as _yh_urlencode

class _YingheNet(object):
    """映盒没有 FongMi 的 self.net 时的 requests 兜底，接口对齐原源用法：
    req/json/batch/cached/peek/clearCache/map/sleep/getCookie/session/getUserAgent。
    cookie 用 Session 持久化，buffer=3 返回 bytes。"""
    def __init__(self):
        self._local = _yh_threading.local()
        self._cache = {}
        self._lock = _yh_threading.Lock()
    def _session(self):
        sess = getattr(self._local, "sess", None)
        if sess is None:
            import requests
            try:
                import urllib3
                urllib3.disable_warnings()
            except Exception:
                pass
            sess = requests.Session()
            self._local.sess = sess
        return sess
    def session(self):
        return self._session()
    def getUserAgent(self):
        return ("Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/130.0.0.0 Mobile Safari/537.36")
    def sleep(self, ms=0):
        try:
            _yh_time.sleep(max(0, float(ms)) / 1000.0)
        except Exception:
            pass
    def req(self, url, options=None):
        options = options or {}
        timeout = (options.get("timeout") or 10000) / 1000.0
        method = str(options.get("method") or "GET").upper()
        kwargs = {"headers": options.get("headers") or {}, "timeout": timeout,
                  "verify": False, "allow_redirects": bool(options.get("redirect", True))}
        if options.get("params"):
            kwargs["params"] = options["params"]
        data = options.get("data")
        if data is not None:
            if options.get("postType") == "json":
                kwargs["json"] = data
            else:
                kwargs["data"] = data
        try:
            r = self._session().request(method, url, **kwargs)
        except Exception as e:
            return {"code": 0, "content": "", "headers": {}, "error": str(e)}
        if options.get("buffer") == 3:
            content = r.content
        else:
            if not r.encoding or r.encoding.lower() in ("iso-8859-1",):
                r.encoding = "utf-8"
            content = r.text
        return {"code": r.status_code, "content": content,
                "headers": dict(r.headers), "error": ""}
    def json(self, url, options=None):
        r = self.req(url, options)
        if r.get("error"):
            raise ValueError(str(r["error"]))
        content = r.get("content")
        if isinstance(content, bytes):
            content = content.decode("utf-8", "ignore")
        return _yh_json.loads(content)
    def batch(self, reqs, workers=4):
        reqs = list(reqs or [])
        out = [None] * len(reqs)
        def _one(i, item):
            try:
                out[i] = self.req(item.get("url"), item.get("options"))
            except Exception as e:
                out[i] = {"code": 0, "content": "", "headers": {}, "error": str(e)}
        try:
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(max_workers=max(1, int(workers or 4))) as ex:
                list(ex.map(lambda p: _one(p[0], p[1]), enumerate(reqs)))
        except Exception:
            for i, item in enumerate(reqs):
                _one(i, item)
        return out
    def map(self, items, fn, workers=4):
        items = list(items or [])
        out = [None] * len(items)
        def _one(i, item):
            try:
                out[i] = fn(item, i)
            except Exception:
                out[i] = None
        try:
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(max_workers=max(1, int(workers or 4))) as ex:
                list(ex.map(lambda p: _one(p[0], p[1]), enumerate(items)))
        except Exception:
            for i, item in enumerate(items):
                _one(i, item)
        return out
    def cached(self, key, options, fn):
        ttl = ((options or {}).get("ttl") or 0) / 1000.0
        now = _yh_time.time()
        with self._lock:
            hit = self._cache.get(key)
            if hit and hit[0] > now:
                return hit[1]
        value = fn()
        if ttl > 0:
            with self._lock:
                self._cache[key] = (now + ttl, value)
        return value
    def peek(self, key):
        with self._lock:
            hit = self._cache.get(key)
            if hit and hit[0] > _yh_time.time():
                return hit[1]
        return None
    def clearCache(self, key=None):
        with self._lock:
            if key is None:
                self._cache.clear()
            else:
                self._cache.pop(key, None)
    def getCookie(self, url):
        try:
            jar = self._session().cookies
            return "; ".join("%s=%s" % (c.name, c.value) for c in jar)
        except Exception:
            return ""

def _yh_install():
    _orig_init = Spider.__init__
    def __init__(self, *args, **kwargs):
        _orig_init(self, *args, **kwargs)
        net = getattr(self, "net", None)
        if net is None or not hasattr(net, "req"):
            try:
                self.net = _YingheNet()
            except Exception:
                object.__setattr__(self, "net", _YingheNet())
    Spider.__init__ = __init__
    if not hasattr(Spider, "proxyUrl"):
        def proxyUrl(self, params=None):
            base = "http://127.0.0.1:9978/proxy?do=py"
            if params:
                base += "&" + _yh_urlencode(params)
            return base
        Spider.proxyUrl = proxyUrl
    if not hasattr(Spider, "localProxy"):
        def localProxy(self, params):
            proxy = getattr(self, "proxy", None)
            if callable(proxy):
                return proxy(params)
            return [404, "text/plain; charset=utf-8", "Proxy not configured"]
        Spider.localProxy = localProxy
    # 映盒可能不带参调用，补默认参
    _orig_home = getattr(Spider, "homeContent", None)
    if _orig_home:
        def homeContent(self, filter=False):
            return _orig_home(self, filter)
        Spider.homeContent = homeContent
    _orig_cat = getattr(Spider, "categoryContent", None)
    if _orig_cat:
        def categoryContent(self, tid, pg=1, filter=False, extend=""):
            return _orig_cat(self, tid, pg, filter, extend)
        Spider.categoryContent = categoryContent
    _orig_search = getattr(Spider, "searchContent", None)
    if _orig_search:
        def searchContent(self, key, quick=False, pg="1"):
            return _orig_search(self, key, quick, pg)
        Spider.searchContent = searchContent
    _orig_player = getattr(Spider, "playerContent", None)
    if _orig_player:
        def playerContent(self, flag, id, vipFlags=None):
            return _orig_player(self, flag, id, vipFlags)
        Spider.playerContent = playerContent
    _orig_detail = getattr(Spider, "detailContent", None)
    if _orig_detail:
        def detailContent(self, ids):
            if isinstance(ids, str):
                ids = [ids]
            return _orig_detail(self, ids)
        Spider.detailContent = detailContent

_yh_install()
