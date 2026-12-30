# 站点：https://5kp10.vip  「555电影」MacCMS10 + 定制主题 mxtheme
# 发布页：https://555a2.com / https://55kan3.top（站点导航“回家地址”指向它，发布页自身也可能换）
# 路线：MacCMS 定制主题 + 动态域名（movie-routing.php 探云 + 发布页 base64 域池兜底）
# 依赖：requests（壳端自带）、base.spider；只用标准库，不装 lxml/bs4
# 接口：homeContent / homeVideoContent / categoryContent / detailContent
#       searchContent / playerContent / init / localProxy
# vod_id：纯数字站点 id，等价 /voddetail/{id}.html
# 播放id：{id}-{sid}-{nid}，等价 /vodplay/{id}-{sid}-{nid}.html（sid 为线路号，nid 为集号）
# 分页：/vodshow/{tid}--------{pg}---.html，尾页链接给真 pagecount（电影 4984 / 剧集 3375）
# 播放：player_aaaa 直出 m3u8（18 条线路全实测 #EXTM3U），清单内是相对路径，必须走 localProxy 重写
# 已知：movie-routing.php 推荐域常是停放页，必须按“555电影 + /voddetail/”双判才算有效主域

import base64
import html
import json
import re
import time
from urllib.parse import parse_qs, quote, urljoin

import requests
from base.spider import Spider


class Spider(Spider):
    # 站名：客户端列表里显示的名字
    SITE_NAME = '555电影'
    # 起始主域：站点挂了会依次往下试，最后一个可用者被缓存
    SEEDS = ('https://5kp10.vip', 'https://5k38.top', 'https://vod555.me', 'https://555a7.com')
    # 发布页种子：主域全挂时从这里重新取域池，发布页换新地址时靠“回家地址”锚点补进来
    RELEASE_PAGES = ('https://555a2.com', 'https://55kan3.top')
    # 每页条数：站点分类页固定 23 条，写别的值会和本地切片错位
    LIMIT = 23
    # 单条 vod_play_url 上限：客户端 2048B 截断，留 148B 余量
    SEG = 1900
    # 页面缓存：列表/详情 300s，够一次点击流用，又不会让换域后的数据滞留太久
    TTL = 300
    # 主域缓存：解析一次要探 3~10 个域，缓 10 分钟避免每页都探
    TTL_BASE = 600
    # 失败冷却：单页失败 30s 内直接返回空，避免整页卡在重试
    COOL = 30
    # 探域上限：域池可能很长，最多探 12 个，防止首页卡 30s
    MAX_PROBE = 12
    # 安卓 UA：站点对桌面 UA 会下发不同的导航结构
    UA = ('Mozilla/5.0 (Linux; Android 12; Pixel 5) AppleWebKit/537.36 '
          '(KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36')

    # 当前主域与解析时间（类属性：多实例共享，避免每次 init 重探）
    _B = {'u': '', 't': 0.0}
    # 已验证可用的发布页，以及“主域 -> 发布页”的反向学习结果
    _REL = {'pages': [], 't': 0.0}
    # 页面缓存：key 为相对路径或绝对 URL
    _C = {}
    # 失败冷却：key 同上，value 为失败时间戳
    _F = {}

    # 初始化：只绑定 session/headers，绝不清空类属性缓存（清空会让首页每次重新探域）
    def init(self, extend=''):
        self.session = requests.Session()
        # 站点证书链不完整，校验会直接抛 SSLError；只影响本站，媒体 CDN 走同一 session
        self.session.verify = False
        try:
            requests.packages.urllib3.disable_warnings()
        except Exception:
            pass
        self.headers = {
            'User-Agent': self.UA,
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9',
        }
        self.session.headers.update(self.headers)
        # 代理可选：extend 里传 {"proxy": "http://127.0.0.1:7890"} 时全站走它，留空则直连
        self.proxies = None
        try:
            cfg = json.loads(extend) if isinstance(extend, str) and extend.strip() else extend
            p = cfg.get('proxy') if isinstance(cfg, dict) else ''
            if p:
                self.proxies = {'http': str(p), 'https': str(p)}
        except Exception:
            self.proxies = None

    # 客户端列表显示名
    def getName(self):
        return self.SITE_NAME

    # ── 动态域名 ────────────────────────────────────────────────────────────
    # 当前可用主域：缓存内直接用，过期才重新解析；解析失败保留旧值，宁可试旧域也不返回空
    def base(self):
        cur = self._B.get('u') or ''
        if cur and time.time() - (self._B.get('t') or 0) < self.TTL_BASE:
            return cur
        found = self._resolve()
        if found:
            self._B['u'] = found
            self._B['t'] = time.time()
            return found
        return cur or self.SEEDS[0]

    # 判定一个 HTML 是不是真站点：标题/导航有“555电影”，且有 /voddetail/ 详情链接
    # 只判 HTTP 200 会把停放页 amj53.com 当成主域，实测该页 12KB 无任何影视内容
    def _is_site(self, text):
        if not text or len(text) < 20000:
            return False
        if '/voddetail/' not in text or '/vodshow/' not in text:
            return False
        return '555电影' in text

    # 判定是不是发布页：标题里带“555电影APP下载/永久发布页”，且没有详情链接
    def _is_release(self, text):
        if not text:
            return False
        if '/voddetail/' in text:
            return False
        return ('发布页' in text) or ('555电影APP下载' in text)

    # 从发布页里抽域池：优先解 data-* 的 base64 JSON（site_main/site_1..3），再兜底正文裸域名
    def _rel_domains(self, text):
        hosts = []
        for raw in re.findall(r'data-[a-z0-9-]+="([A-Za-z0-9+/=]{16,})"', text):
            try:
                payload = base64.b64decode(raw + '=' * (-len(raw) % 4)).decode('utf-8', 'ignore')
                obj = json.loads(payload)
            except Exception:
                continue
            for v in obj.values() if isinstance(obj, dict) else []:
                if isinstance(v, str):
                    hosts.append(v)
        # 正文里常直接写“推荐 55dy96.com”，这类裸域名只有正文里才有
        for h in re.findall(r'(?<![a-z0-9@/.-])([a-z0-9][a-z0-9-]{2,}\.(?:com|top|vip|me|net|cc|tv))', text, re.I):
            hosts.append(h)
        out, seen = [], set()
        for h in hosts:
            h = str(h).strip().lower()
            h = re.sub(r'^https?://', '', h).split('/')[0].split('?')[0]
            if not re.match(r'^[a-z0-9][a-z0-9.-]*\.[a-z]{2,}$', h):
                continue
            # 资源/CDN/导航站点不能当主域，探这些只会浪费时间
            if any(k in h for k in ('baidu', 'qq.com', 'meituan', 'cloudflare', 'w3.org',
                                    'i4.cn', 'ios222', 'gimg', 'vpic', 'cdn', 'jisu')):
                continue
            if h in seen:
                continue
            seen.add(h)
            out.append('https://' + h)
        return out

    # 记录可用发布页（最多留 6 个），下次解析优先用最近验证过的
    def _note_release(self, url):
        u = url.rstrip('/')
        pages = self._REL.setdefault('pages', [])
        if u not in pages:
            pages.insert(0, u)
            del pages[6:]
        self._REL['t'] = time.time()

    # 发布页候选列表：先学习结果，再种子，去重保序
    def _rel_list(self):
        out = []
        for u in list(self._REL.get('pages') or []) + list(self.RELEASE_PAGES):
            u = u.rstrip('/')
            if u and u not in out:
                out.append(u)
        return out

    # 站点页里的“回家地址/永久地址/最新地址”锚点就是发布页入口，发现即记下
    # 这样发布页换域名后，只要站点还能开，下一轮就能顺着新锚点找到新发布页
    def _learn_release(self, text):
        if not text:
            return
        for href, label in re.findall(r'<a[^>]+href="(https?://[^"]+)"[^>]*>(.*?)</a>', text, re.S):
            plain = re.sub(r'<[^>]+>', '', label)
            if any(k in plain for k in ('回家', '发布页', '永久地址', '最新地址')):
                self._note_release(href.split('?')[0])

    # 主域解析：发布页优先（movie-routing 只当线索），候选逐个探活，首个真站点即返回
    # 顺序很重要：先发布页→再其域池→最后种子，避免把停放页推荐域顶到前面
    def _resolve(self):
        queue = self._rel_list()
        probed, seen = 0, set()
        while queue and probed < self.MAX_PROBE:
            url = queue.pop(0).rstrip('/')
            if url in seen:
                continue
            seen.add(url)
            probed += 1
            if self._is_site(self._text(url + '/')):
                return url
            if self._is_release(self._text(url + '/')):
                self._note_release(url)
                page = self._text(url + '/')
                for c in self._rel_domains(page):
                    if c not in seen:
                        queue.append(c)
        for seed in self.SEEDS:
            s = seed.rstrip('/')
            if s in seen:
                continue
            seen.add(s)
            probed += 1
            if probed > self.MAX_PROBE + 1:
                break
            if self._is_site(self._text(s + '/')):
                return s
        return ''

    # ── HTTP ────────────────────────────────────────────────────────────────
    # 取文本：绝对 URL 直取，相对路径按当前主域拼；返回空串表示不可用
    def _text(self, url, ref='', timeout=12):
        if not url:
            return ''
        try:
            h = dict(self.headers)
            if ref:
                h['Referer'] = ref
            r = self.session.get(url, headers=h, timeout=timeout, proxies=self.proxies)
            if r.status_code == 200 and len(r.content) > 1000:
                return r.text
        except Exception:
            return ''
        return ''

    # 取字节：给 localProxy 的 m3u8/ts/key/图片用，不做文本解码
    def _raw(self, url, timeout=20):
        try:
            r = self.session.get(url, headers=self.headers, timeout=timeout, proxies=self.proxies)
            return r.status_code, (r.headers.get('Content-Type') or ''), r.content
        except Exception:
            return 0, '', b''

    # 带缓存取页面：同一路径 300s 内复用；失败写 30s 冷却，冷却期内不再打站点
    # 失败时作废主域缓存并重解析一次 —— 站点换域时这里是最先感知到的位置
    def _page(self, path, ttl=None, ref=''):
        ttl = self.TTL if ttl is None else ttl
        key = path
        hit = self._C.get(key)
        if hit and time.time() - hit[0] < ttl:
            return hit[1]
        cooled = self._F.get(key)
        if cooled and time.time() - cooled < self.COOL:
            return ''
        url = path if path.startswith('http') else self.base() + path
        text = self._text(url, ref=ref)
        if not text and not path.startswith('http'):
            # 站点维度失效：清缓存重新解析，解析后换域再试一次
            self._B['u'] = ''
            text = self._text(self.base() + path, ref=ref)
        if text:
            self._C[key] = (time.time(), text)
            if len(self._C) > 120:
                self._C.clear()
            return text
        self._F[key] = time.time()
        return ''

    # ── 通用解析 ────────────────────────────────────────────────────────────
    # 去标签 + 还原常见实体；列表里的标题、备注都走这里
    def _clean(self, s):
        s = re.sub(r'<[^>]+>', '', s or '')
        for a, b in (('&nbsp;', ' '), ('&amp;', '&'), ('&lt;', '<'), ('&gt;', '>'),
                     ('&quot;', '"'), ('&#39;', "'"), ('&mdash;', '—'), ('\\/', '/')):
            s = s.replace(a, b)
        return re.sub(r'\s+', ' ', s).strip()

    # 相对封面拼成绝对地址：站点封面是 /upload/...，换域后必须跟着新域走
    # 必须先 unescape：data-original 里的 & 写成 &amp;，原样返回百度图床会 400、封面全空白
    def _abs(self, u):
        u = html.unescape((u or '').strip())
        if not u:
            return ''
        if u.startswith('//'):
            return 'https:' + u
        if u.startswith('http'):
            return u
        return self.base() + u

    # 列表卡片解析：分类页/搜索页/首页区块都是同一套 module-poster-item 结构
    # 只取当前页数据，绝不逐条请求详情补封面（那样一页 23 次请求，页面会卡住）
    def _cards(self, text, limit=0):
        out, seen = [], set()
        for m in re.finditer(r'<a href="/voddetail/(\d+)\.html" title="([^"]*)" '
                             r'class="module-poster-item module-item">(.*?)</a>', text, re.S):
            vid, name, body = m.group(1), self._clean(m.group(2)), m.group(3)
            if vid in seen:
                continue
            seen.add(vid)
            note = re.search(r'module-item-note">(.*?)</div>', body, re.S)
            pic = re.search(r'data-original="([^"]+)"', body)
            out.append({
                'vod_id': vid,
                'vod_name': name,
                'vod_pic': self._abs(pic.group(1) if pic else ''),
                'vod_remarks': self._clean(note.group(1)) if note else '',
            })
            if limit and len(out) >= limit:
                break
        return out

    # 搜索结果卡片：class 是 module-card-item（分类页是 module-poster-item，两套不能混用）
    # 标题带 <em> 关键词高亮，必须剥标签，否则客户端会显示“<em>庆</em>余年”
    def _search_cards(self, text):
        out, seen = [], set()
        for part in text.split('<div class="module-card-item module-item">')[1:]:
            m = re.search(r'href="/voddetail/(\d+)\.html"', part)
            if not m:
                continue
            vid = m.group(1)
            if vid in seen:
                continue
            seen.add(vid)
            name = re.search(r'class="module-card-item-title"[^>]*>(.*?)</div>', part, re.S)
            note = re.search(r'class="module-item-note">(.*?)</div>', part, re.S)
            pic = re.search(r'data-original="([^"]+)"', part)
            out.append({
                'vod_id': vid,
                'vod_name': self._clean(name.group(1)) if name else vid,
                'vod_pic': self._abs(pic.group(1) if pic else ''),
                'vod_remarks': self._clean(note.group(1)) if note else '',
            })
        return out


    # 分类目录：站点一级导航只有这 5 个（福利在另一个域名上，短剧独立 tid 126）
    def _classes(self):
        return [
            {'type_id': '1', 'type_name': '电影'},
            {'type_id': '2', 'type_name': '连续剧'},
            {'type_id': '3', 'type_name': '综艺纪录'},
            {'type_id': '4', 'type_name': '动漫'},
            {'type_id': '126', 'type_name': '短剧'},
            {'type_id': '124', 'type_name': '福利'},
            {'type_id': 'netflix', 'type_name': 'Netflix'},
        ]

    # ── 六接口 ──────────────────────────────────────────────────────────────
    # 首页：5 个热门区块（剧/影/动漫/综艺/短剧）各 12 条，拼接后按 id 去重
    def homeContent(self, filter):
        text = self._page('/')
        self._learn_release(text)
        items, seen = [], set()
        for part in text.split('module home-hot-section')[1:]:
            for vod in self._cards(part, 12):
                if vod['vod_id'] in seen:
                    continue
                seen.add(vod['vod_id'])
                items.append(vod)
        return {'class': self._classes(), 'filters': {}, 'list': items}

    # 首页轮播：9 张 banner，标题/备注在 <a> 外面的 mobile-v-info 里，不能只抓 <a> 内部
    def homeVideoContent(self):
        text = self._page('/')
        out, seen = [], set()
        for part in text.split('<div class="swiper-slide">')[1:]:
            m = re.search(r'<a href="/voddetail/(\d+)\.html"', part)
            if not m:
                continue
            vid = m.group(1)
            if vid in seen:
                continue
            seen.add(vid)
            bg = re.search(r'data-bg="([^"]*)"', part)
            name = re.search(r'class="v-title">\s*<span>(.*?)</span>', part, re.S)
            note = re.search(r'class="v-ins">\s*<p>(.*?)</p>', part, re.S)
            out.append({
                'vod_id': vid,
                'vod_name': self._clean(name.group(1)) if name else vid,
                'vod_pic': self._abs(self._clean(bg.group(1)) if bg else ''),
                'vod_remarks': self._clean(note.group(1)) if note else '',
            })
        return {'list': out}

    # 分类：pagecount 只取“尾页”链接里的真实最大页码；没有尾页时按满页 +1 滑动窗口估
    # 站点筛选/排序参数不带页码，硬拼会返回 0 条，所以不做伪 filters
    def categoryContent(self, tid, pg, filter, extend):
        try:
            page = max(1, int(str(pg).strip() or 1))
        except Exception:
            page = 1
        if str(tid) == 'netflix':
            # Netflix 标签页：与分类页同一套卡片结构，分页是 /label/netflix/page/{n}.html（共 74 页）
            # 每页 16 条 ≠ LIMIT 23，满页估页数不适用，必须取分页链接里的最大页码
            path = '/label/netflix.html' if page <= 1 else '/label/netflix/page/%d.html' % page
            text = self._page(path)
            items = self._cards(text)
            pages = [int(x) for x in re.findall(r'/label/netflix/page/(\d+)\.html', text)]
            if pages:
                pagecount = max(pages)
            elif items:
                pagecount = page + 1
            else:
                pagecount = page
            return {
                'page': page,
                'pagecount': pagecount,
                'limit': self.LIMIT,
                'total': pagecount * self.LIMIT,
                'list': items,
            }
        tid = re.sub(r'\D', '', str(tid or '')) or '1'
        text = self._page('/vodshow/%s--------%d---.html' % (tid, page))
        items = self._cards(text)
        last = [int(x) for x in re.findall(r'/vodshow/%s-{4,}(\d+)-{2,}\.html' % tid, text)]
        if last:
            pagecount = max(last)
        elif len(items) >= self.LIMIT:
            pagecount = page + 1
        else:
            pagecount = page
        return {
            'page': page,
            'pagecount': pagecount,
            'limit': self.LIMIT,
            # 站点分类页不返回总数，按“每页 23 条”估算，仅用于显示
            'total': pagecount * self.LIMIT,
            'list': items,
        }

    # 详情：一次请求拿齐 标题/封面/简介/上映年/集数备注 + 18 条线路的集数表
    # 线路名与播出块按文档顺序一一对应（实测 tab 顺序 === module-play-list 块顺序）
    def detailContent(self, ids):
        raw = ids[0] if isinstance(ids, (list, tuple)) and ids else ids
        m = re.search(r'(\d{3,})', str(raw or ''))
        if not m:
            return {'list': []}
        vid = m.group(1)
        text = self._page('/voddetail/%s.html' % vid)
        if not text:
            return {'list': []}
        name = re.search(r'<h1[^>]*>(.*?)</h1>', text, re.S)
        # 详情封面多是外站图床的完整地址（西瓜/mtzy/百度图床），只认 /upload/ 相对路径会永远抓不到
        pic = (re.search(r'data-original="([^"]*/upload/vod/[^"]+)"', text)
               or re.search(r'data-original="([^"]+)"', text))
        desc = re.search(r'module-info-introduction-content[^>]*>(.*?)</div>', text, re.S)
        # 信息栏是 module-info-item 列表：主演/导演/上映/更新/集数，逐行取“标签：值”
        info = {}
        for row in re.findall(r'<div class="module-info-item">(.*?)</div>', text, re.S):
            plain = self._clean(row)
            if '：' in plain:
                k, v = plain.split('：', 1)
                info[k.strip()] = v.strip()
        year = re.search(r'(19|20)\d{2}', info.get('上映', ''))
        # 选集：先取 tab 名（按顺序），再按文档顺序切出每个播出块，块内 sids 一一对应
        tabs = re.findall(r'data-dropdown-value="([^"]+)"', text)
        pos = [m.start() for m in re.finditer('class="module-play-list-content', text)]
        froms, urls, seen_sid = [], [], set()
        for i, p in enumerate(pos):
            end = pos[i + 1] if i + 1 < len(pos) else min(len(text), p + 40000)
            block = text[p:end]
            links = list(re.finditer(
                r'href="/vodplay/%s-(\d+)-(\d+)\.html"(.*?)</a>' % vid, block, re.S))
            if not links:
                continue
            sid = links[0].group(1)
            if sid in seen_sid:
                continue
            seen_sid.add(sid)
            eps = []
            for lm in links:
                nid = int(lm.group(2))
                em = re.search(r'<span>(.*?)</span>', lm.group(3), re.S)
                ep_name = self._clean(em.group(1)) if em else '第%02d集' % nid
                eps.append((nid, ep_name, lm.group(1), lm.group(2)))
            eps.sort()
            label = self._clean(tabs[i]) if i < len(tabs) else '线路%d' % (i + 1)
            # 线路名去重：同名时补序号，避免客户端把两条线路显示成一条
            label = label.replace('$$$', ' ').replace('#', ' ').strip() or '线路%d' % (i + 1)
            if label in froms:
                label = '%s(%d)' % (label, froms.count(label) + 1)
            # 1900B 分段：长剧集必须切段，否则客户端 2048B 截断后半段集数直接丢
            chunks, cur, size = [], [], 0
            for nid, ep_name, s_id, n_id in eps:
                piece = '%s$%s-%s-%s' % (ep_name, vid, s_id, n_id)
                n = len(piece.encode('utf-8')) + 1
                if cur and size + n > self.SEG:
                    chunks.append(cur)
                    cur, size = [], 0
                cur.append(piece)
                size += n
            if cur:
                chunks.append(cur)
            for ci, chunk in enumerate(chunks):
                froms.append(label if ci == 0 else '%s(%d)' % (label, ci + 1))
                urls.append('#'.join(chunk))
        if not froms:
            # 没有集数表说明该条目是未上映/预告页，按空详情返回，不编造播放地址
            froms, urls = [], []
        vod = {
            'vod_id': vid,
            'vod_name': self._clean(name.group(1)) if name else vid,
            'vod_pic': self._abs(pic.group(1) if pic else ''),
            'vod_year': year.group(0) if year else '',
            'vod_area': info.get('地区', ''),
            'vod_remarks': info.get('集数', '') or info.get('更新', ''),
            'vod_actor': info.get('主演', ''),
            'vod_director': info.get('导演', ''),
            'vod_content': self._clean(desc.group(1)) if desc else '',
            'vod_play_from': '$$$'.join(froms),
            'vod_play_url': '$$$'.join(urls),
        }
        return {'list': [vod]}

    # 搜索：站点搜索结果只有一页（第 2 页 404），所以 pagecount 固定 1，多页时本地切片
    def searchContent(self, key, quick, pg='1'):
        kw = str(key or '').strip()
        if not kw:
            # 空关键词：直接返回空结果，pagecount 由切片规则给出（0 条 = 1 页占位）
            pages = max(1, 0)
            return {'list': [], 'page': 1, 'pagecount': pages, 'limit': self.LIMIT, 'total': 0}
        text = self._page('/vodsearch/%s-------------.html' % quote(kw, ''))
        items = self._search_cards(text)
        try:
            page = max(1, int(str(pg).strip() or 1))
        except Exception:
            page = 1
        # 站点搜索不分页（结果页第 2 页直接 404），pagecount 由结果条数按每页 23 条算出
        # 客户端翻页时从同一份结果本地切片，避免出现空页
        pages = max(1, (len(items) + self.LIMIT - 1) // self.LIMIT)
        page = min(page, pages)
        start = (page - 1) * self.LIMIT
        return {'list': items[start:start + self.LIMIT], 'page': page,
                'pagecount': pages, 'limit': self.LIMIT, 'total': len(items)}

    # 播放：点哪集就实时取哪集，不预解析、不缓存播放地址（CDN 票据会过期）
    # player_aaaa 里的 url 是 m3u8 主清单，但清单内是相对路径，必须包 localProxy 重写
    def playerContent(self, flag, id, vipFlags):
        # 客户端可能整段传“第01集$825270-9-1”，也可能只传播放 id，两种都要吃下
        pid = str(id or '')
        if '$' in pid:
            pid = pid.split('$')[-1]
        m = re.match(r'(\d+)-(\d+)-(\d+)', pid)
        if not m:
            return {'parse': 1, 'jx': 1, 'url': '', 'header': self.headers}
        vid, sid, nid = m.groups()
        text = self._page('/vodplay/%s-%s-%s.html' % (vid, sid, nid), ttl=120,
                          ref='%s/voddetail/%s.html' % (self.base(), vid))
        if not text:
            return {'parse': 1, 'jx': 1, 'url': '', 'header': self.headers}
        cfg = re.search(r'var player_aaaa=(\{.*?\})\s*</script>', text, re.S)
        play_url = ''
        if cfg:
            try:
                play_url = str(json.loads(cfg.group(1)).get('url') or '')
            except Exception:
                play_url = ''
        low = play_url.split('?', 1)[0].lower()
        if play_url.startswith('http') and (low.endswith('.m3u8') or 'm3u8' in low):
            # m3u8 走本地代理：主清单里的 2000k/hls/index.m3u8、0000000.ts 都是相对路径
            proxied = '%s?do=m3u8&url=%s&ext=.m3u8' % (self._proxy_base(), quote(play_url, ''))
            return {'parse': 0, 'url': proxied,
                    'header': {'User-Agent': self.UA, 'Referer': self.base() + '/'}}
        if play_url.startswith('http') and low.endswith(('.mp4', '.flv', '.mkv')):
            return {'parse': 0, 'url': play_url,
                    'header': {'User-Agent': self.UA, 'Referer': self.base() + '/'}}
        # 兜底：少数线路给的是播放页而非直链，交给客户端解析
        frame = re.search(r'<iframe[^>]+src="([^"]+)"', text)
        target = frame.group(1) if frame else play_url
        if target.startswith('//'):
            target = 'https:' + target
        return {'parse': 1, 'jx': 1, 'url': target,
                'header': {'User-Agent': self.UA, 'Referer': self.base() + '/'}}

    # ── localProxy ──────────────────────────────────────────────────────────
    # 代理前缀：CatVod 环境用 JProxy 拿真实端口，其他壳回落 9978
    def _proxy_base(self):
        try:
            from com.github.catvod import Proxy as _JProxy
            u = _JProxy.getUrl(True)
            if u:
                return str(u)
        except Exception:
            pass
        return 'http://127.0.0.1:9978/proxy'

    # 本地代理：do=m3u8 重写清单（相对路径→绝对→再包代理），do=ts/key 透传字节，do=img 返真实 MIME
    # 空内容一律 404，不能返回 200 空体（客户端会当成“加载完成但无画面”）
    def localProxy(self, param):
        do, url = '', ''
        if isinstance(param, dict):
            do = str(param.get('do') or '')
            url = str(param.get('url') or '')
        else:
            q = parse_qs(str(param or '').split('?', 1)[-1])
            do = (q.get('do') or [''])[0]
            url = (q.get('url') or [''])[0]
        if not url:
            return [404, 'text/plain', b'']
        pb = self._proxy_base()
        if do == 'm3u8':
            code, ctype, data = self._raw(url)
            text = data.decode('utf-8', 'ignore') if data else ''
            if code not in (200, 206) or not text.startswith('#EXTM3U'):
                return [404, 'text/plain', b'']
            out = []
            for line in text.splitlines():
                s = line.strip()
                if not s:
                    continue
                if s.startswith('#'):
                    # KEY 的 URI 也要包代理，否则 ts 解密拿不到 key
                    if s.startswith('#EXT-X-KEY') and 'URI="' in s:
                        k = s.split('URI="', 1)[1].split('"', 1)[0]
                        s = s.replace(k, '%s?do=key&url=%s' % (pb, quote(urljoin(url, k), '')))
                    out.append(s)
                    continue
                absu = urljoin(url, s)
                if absu.split('?', 1)[0].lower().endswith('.m3u8'):
                    out.append('%s?do=m3u8&url=%s&ext=.m3u8' % (pb, quote(absu, '')))
                else:
                    out.append('%s?do=ts&url=%s&ext=.ts' % (pb, quote(absu, '')))
            return [200, 'application/vnd.apple.mpegurl', ('\n'.join(out) + '\n').encode('utf-8')]
        code, ctype, data = self._raw(url)
        if code not in (200, 206) or not data:
            return [404, 'text/plain', b'']
        if do == 'img':
            return [200, self._mime(data, ctype), data]
        if do == 'key':
            return [200, 'application/octet-stream', data]
        if do == 'ts':
            return [200, 'video/mp2t' if url.split('?', 1)[0].endswith('.ts') else
                    (ctype or 'application/octet-stream'), data]
        return [404, 'text/plain', b'']

    # 图片真实 MIME：服务端常返 octet-stream，必须按魔数判定，否则客户端不渲染
    def _mime(self, data, ctype=''):
        if data[:3] == b'\xff\xd8\xff':
            return 'image/jpeg'
        if data[:8] == b'\x89PNG\r\n\x1a\n':
            return 'image/png'
        if data[:4] == b'GIF8':
            return 'image/gif'
        if data[:2] == b'BM':
            return 'image/bmp'
        if data[:4] == b'RIFF' and data[8:12] == b'WEBP':
            return 'image/webp'
        low = str(ctype or '').lower()
        return low.split(';')[0] if low.startswith('image/') else 'application/octet-stream'
