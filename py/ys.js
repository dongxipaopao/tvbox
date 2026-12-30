/* =====================================================================
   央视频原生 — 映匣 / CatVod / TVBox type 3 单文件 JS 源 v1.0.0
   作者：Bolinxxlin

   说明：
   - 零外部依赖、纯 JS 内置 TEA + cksum + cKey 协议与 UTF-8/Base64 工具，
     不依赖 CryptoJS / nativeCrypto / Node / Worker，手机端直接导入即可用。
   - 收录央视频 64 路频道（央视全套＋4K/8K＋30+ 省级卫视＋CGTN＋CETV-1），
     点击播放时实时向 bkliveinfo.ysp.cctv.cn 申请原生明文 HLS（m3u8），
     自动附带 qqlive 请求头，并支持 fhd -> shd -> hd 自动降级。
   ===================================================================== */
(function () {
  "use strict";

  var VERSION = "1.0.0";
  var AUTHOR = "Bolinxxlin";

  var CK_PLATFORM = 4330403;
  var CK_APPVER = "V8.22.1035.3031";
  var CK_TEA_HEX = "59b2f7cf725ef43c34fdd7c123411ed3";
  var CK_GTEA_HEX = "110dbec10c23e7d2e56a1cad6914ef1b";
  var CK_XOR = [132, 46, 237, 8, 240, 102, 230, 234, 72, 180, 202, 169, 145, 237, 111, 243];
  var CK_GXOR = [179, 201, 83, 160, 105, 19, 173, 77];
  var BK_H264_B64 = "SCgzMDoxMDgwLDYwOjEwODB8MzA6MTA4MCw2MDoxMDgwKQ==";
  var PLAY_HEADERS = {
    "User-Agent": "qqlive",
    "Referer": "https://www.yangshipin.cn/"
  };

  // [slug, 名称, sid(cnlid), pid(livepid), 默认清晰度, 分组]
  var CH_TABLE = [
    // 央视
    ["cctv1", "CCTV-1 综合", "2024078201", "600001859", "fhd", "cctv"],
    ["cctv2", "CCTV-2 财经", "2024075401", "600001800", "fhd", "cctv"],
    ["cctv3", "CCTV-3 综艺", "2024068501", "600001801", "fhd", "cctv"],
    ["cctv4", "CCTV-4 中文国际", "2029797101", "600001814", "fhd", "cctv"],
    ["cctv5", "CCTV-5 体育", "2024078401", "600001818", "fhd", "cctv"],
    ["cctv5p", "CCTV-5+ 体育赛事", "2024078001", "600001817", "fhd", "cctv"],
    ["cctv6", "CCTV-6 电影", "2013693901", "600108442", "fhd", "cctv"],
    ["cctv7", "CCTV-7 国防军事", "2024072001", "600004092", "fhd", "cctv"],
    ["cctv8", "CCTV-8 电视剧", "2029793001", "600001803", "fhd", "cctv"],
    ["cctv9", "CCTV-9 纪录", "2024078601", "600004078", "fhd", "cctv"],
    ["cctv10", "CCTV-10 科教", "2024078701", "600001805", "fhd", "cctv"],
    ["cctv11", "CCTV-11 戏曲", "2027248701", "600001806", "fhd", "cctv"],
    ["cctv12", "CCTV-12 社会与法", "2027248801", "600001807", "fhd", "cctv"],
    ["cctv13", "CCTV-13 新闻", "2029797201", "600001811", "fhd", "cctv"],
    ["cctv14", "CCTV-14 少儿", "2027248901", "600001809", "fhd", "cctv"],
    ["cctv15", "CCTV-15 音乐", "2027249001", "600001815", "fhd", "cctv"],
    ["cctv16", "CCTV-16 奥林匹克", "2027249101", "600098637", "fhd", "cctv"],
    ["cctv164k", "CCTV-16 4K", "2027249301", "600099502", "fhd", "cctv"],
    ["cctv17", "CCTV-17 农业农村", "2027249401", "600001810", "fhd", "cctv"],
    ["cctv4k", "CCTV-4K 超高清", "2029810301", "600002264", "fhd", "cctv"],
    ["cctv8k", "CCTV-8K 超高清", "2026774101", "600156816", "fhd", "cctv"],
    ["cctvfyjc", "CCTV 风云剧场", "2025637102", "600099658", "shd", "cctv"],
    ["cctvdyjc", "CCTV 第一剧场", "2026874202", "600099655", "shd", "cctv"],
    ["cctvhjjc", "CCTV 怀旧剧场", "2026874302", "600099620", "shd", "cctv"],
    // 卫视
    ["bjws", "北京卫视", "2024052703", "600002309", "fhd", "ws"],
    ["jsws", "江苏卫视", "2024171103", "600002521", "fhd", "ws"],
    ["dfws", "东方卫视", "2024054503", "600002483", "fhd", "ws"],
    ["zjws", "浙江卫视", "2024054703", "600002520", "fhd", "ws"],
    ["hnws", "湖南卫视", "2024054803", "600002475", "fhd", "ws"],
    ["hbws", "湖北卫视", "2024171203", "600002508", "fhd", "ws"],
    ["gdws", "广东卫视", "2024060903", "600002485", "fhd", "ws"],
    ["gxws", "广西卫视", "2024060703", "600002509", "fhd", "ws"],
    ["hljws", "黑龙江卫视", "2029797003", "600002498", "fhd", "ws"],
    ["hainanws", "海南卫视", "2024055603", "600002506", "fhd", "ws"],
    ["cqws", "重庆卫视", "2024061103", "600002531", "fhd", "ws"],
    ["szws", "深圳卫视", "2024061303", "600002481", "fhd", "ws"],
    ["scws", "四川卫视", "2024061403", "600002516", "fhd", "ws"],
    ["henanws", "河南卫视", "2029797303", "600002525", "fhd", "ws"],
    ["dnws", "东南卫视", "2024061503", "600002484", "fhd", "ws"],
    ["gzws", "贵州卫视", "2024061603", "600002490", "fhd", "ws"],
    ["jxws", "江西卫视", "2024061703", "600002503", "fhd", "ws"],
    ["lnws", "辽宁卫视", "2024171303", "600002505", "fhd", "ws"],
    ["ahws", "安徽卫视", "2024171403", "600002532", "fhd", "ws"],
    ["hebws", "河北卫视", "2024171503", "600002493", "fhd", "ws"],
    ["sdws", "山东卫视", "2029787903", "600002513", "fhd", "ws"],
    ["tjws", "天津卫视", "2019927003", "600152137", "fhd", "ws"],
    ["jlws", "吉林卫视", "2025561503", "600190405", "fhd", "ws"],
    ["saxws", "陕西卫视", "2029795103", "600190400", "fhd", "ws"],
    ["nxws", "宁夏卫视", "2025608503", "600190737", "fhd", "ws"],
    ["nmgws", "内蒙古卫视", "2025561203", "600190401", "fhd", "ws"],
    ["ynws", "云南卫视", "2025561303", "600190402", "fhd", "ws"],
    ["shanxiws", "山西卫视", "2025560803", "600190407", "fhd", "ws"],
    ["gsws", "甘肃卫视", "2025561703", "600190408", "fhd", "ws"],
    ["qhws", "青海卫视", "2025559103", "600190406", "fhd", "ws"],
    ["xizangws", "西藏卫视", "2025558003", "600190403", "fhd", "ws"],
    ["xjws", "新疆卫视", "2019927403", "600152138", "fhd", "ws"],
    ["guoxue", "国学频道", "2029360403", "600213139", "fhd", "ws"],
    // CGTN 与教育
    ["cgtn", "CGTN 英语", "2024181701", "600014550", "fhd", "cgtn"],
    ["cgtnfr", "CGTN 法语", "2024181801", "600084704", "fhd", "cgtn"],
    ["cgtnru", "CGTN 俄语", "2024181901", "600084758", "fhd", "cgtn"],
    ["cgtnar", "CGTN 阿拉伯语", "2024182001", "600084782", "fhd", "cgtn"],
    ["cgtnes", "CGTN 西班牙语", "2024182101", "600084744", "fhd", "cgtn"],
    ["cgtndoc", "CGTN 纪录", "2024182301", "600084781", "fhd", "cgtn"],
    ["cetv1", "CETV-1 中国教育", "2022823801", "600171827", "fhd", "cgtn"]
  ];

  var CHANNELS = [];
  var CH_MAP = {};
  for (var i = 0; i < CH_TABLE.length; i++) {
    var row = CH_TABLE[i];
    var ch = {
      slug: row[0],
      name: row[1],
      sid: row[2],
      pid: row[3],
      defn: row[4],
      group: row[5]
    };
    CHANNELS.push(ch);
    CH_MAP[ch.slug] = ch;
  }

  /* =====================================================================
     纯 JS 二进制与编码工具（QuickJS 零外部依赖）
     ===================================================================== */
  function utf8Bytes(str) {
    var out = [];
    for (var i = 0; i < str.length; i++) {
      var c = str.charCodeAt(i);
      if (c < 0x80) {
        out.push(c);
      } else if (c < 0x800) {
        out.push(0xc0 | (c >> 6), 0x80 | (c & 0x3f));
      } else if (c >= 0xd800 && c <= 0xdbff && i + 1 < str.length) {
        var c2 = str.charCodeAt(++i);
        var cp = 0x10000 + ((c & 0x3ff) << 10) + (c2 & 0x3ff);
        out.push(
          0xf0 | (cp >> 18),
          0x80 | ((cp >> 12) & 0x3f),
          0x80 | ((cp >> 6) & 0x3f),
          0x80 | (cp & 0x3f)
        );
      } else {
        out.push(0xe0 | (c >> 12), 0x80 | ((c >> 6) & 0x3f), 0x80 | (c & 0x3f));
      }
    }
    return new Uint8Array(out);
  }

  function b64encodeBytes(bytes) {
    var chars = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    var out = "";
    var i = 0;
    for (; i + 2 < bytes.length; i += 3) {
      var n = (bytes[i] << 16) | (bytes[i + 1] << 8) | bytes[i + 2];
      out += chars[(n >> 18) & 63] + chars[(n >> 12) & 63] + chars[(n >> 6) & 63] + chars[n & 63];
    }
    if (i < bytes.length) {
      var b0 = bytes[i];
      var b1 = (i + 1 < bytes.length) ? bytes[i + 1] : 0;
      var n2 = (b0 << 16) | (b1 << 8);
      out += chars[(n2 >> 18) & 63] + chars[(n2 >> 12) & 63] + (i + 1 < bytes.length ? chars[(n2 >> 6) & 63] : "=") + "=";
    }
    return out;
  }

  function randBytes(n) {
    var out = new Uint8Array(n);
    for (var i = 0; i < n; i++) out[i] = Math.floor(Math.random() * 256);
    return out;
  }

  function toHex(u8) {
    var s = "";
    for (var i = 0; i < u8.length; i++) {
      var h = u8[i].toString(16);
      s += (h.length === 1 ? "0" + h : h);
    }
    return s;
  }

  function fromHex(s) {
    var len = s.length >> 1;
    var out = new Uint8Array(len);
    for (var i = 0; i < len; i++) {
      out[i] = parseInt(s.substr(i * 2, 2), 16);
    }
    return out;
  }

  function u32be(v) {
    var b = new Uint8Array(4);
    new DataView(b.buffer).setUint32(0, v >>> 0);
    return b;
  }

  function concatBytes(parts) {
    var total = 0;
    for (var i = 0; i < parts.length; i++) total += parts[i].length;
    var out = new Uint8Array(total);
    var off = 0;
    for (var j = 0; j < parts.length; j++) {
      out.set(parts[j], off);
      off += parts[j].length;
    }
    return out;
  }

  function lp(s) {
    var d = (typeof s === "string") ? utf8Bytes(s) : s;
    var h = new Uint8Array(2);
    new DataView(h.buffer).setUint16(0, d.length);
    return concatBytes([h, d]);
  }

  function randomUUIDUpper() {
    var h = "0123456789ABCDEF";
    var s = "";
    for (var i = 0; i < 32; i++) {
      s += h.charAt(Math.floor(Math.random() * 16));
    }
    return s;
  }

  /* =====================================================================
     TEA + cksum + cKey 签名算法
     ===================================================================== */
  var CK_TEA = fromHex(CK_TEA_HEX);
  var CK_GTEA = fromHex(CK_GTEA_HEX);

  function keyWords(k) {
    var v = new DataView(k.buffer, k.byteOffset, 16);
    return [v.getUint32(0), v.getUint32(4), v.getUint32(8), v.getUint32(12)];
  }

  var KW_TEA = keyWords(CK_TEA);
  var KW_GTEA = keyWords(CK_GTEA);

  function cksum(buf) {
    var v = 0;
    for (var i = 0; i < buf.length; i++) {
      v = (131 * v + buf[i]) & 2147483647;
    }
    return v;
  }

  function teaPkt(data, kw) {
    var pad = (8 - ((data.length + 10) % 8)) % 8;
    var headByte = new Uint8Array([(randBytes(1)[0] & 248) | pad]);
    var plain = concatBytes([headByte, randBytes(pad), randBytes(2), data, new Uint8Array(7)]);
    var k0 = kw[0], k1 = kw[1], k2 = kw[2], k3 = kw[3];
    var pv = new DataView(plain.buffer, plain.byteOffset, plain.length);
    var out = new Uint8Array(plain.length);
    var ov = new DataView(out.buffer);
    var pp0 = 0, pp1 = 0, pc0 = 0, pc1 = 0;
    for (var off = 0; off < plain.length; off += 8) {
      var m0 = (pv.getUint32(off) ^ pc0) >>> 0;
      var m1 = (pv.getUint32(off + 4) ^ pc1) >>> 0;
      var y = m0, z = m1, s = 0;
      for (var i = 0; i < 16; i++) {
        s = (s + 2654435769) >>> 0;
        y = (y + ((((z << 4) + k0) >>> 0 ^ (z + s) >>> 0 ^ ((z >>> 5) + k1) >>> 0) >>> 0)) >>> 0;
        z = (z + ((((y << 4) + k2) >>> 0 ^ (y + s) >>> 0 ^ ((y >>> 5) + k3) >>> 0) >>> 0)) >>> 0;
      }
      var c0 = (y ^ pp0) >>> 0;
      var c1 = (z ^ pp1) >>> 0;
      ov.setUint32(off, c0);
      ov.setUint32(off + 4, c1);
      pp0 = m0; pp1 = m1; pc0 = c0; pc1 = c1;
    }
    return out;
  }

  function ckGuard(ts, guid) {
    var tail = function (v) {
      var t = String(v);
      return t.length >= 5 ? t.slice(-5) : "";
    };
    var body = concatBytes([u32be(ts), lp(tail(guid)), lp(tail("null")), lp(tail("null")), lp("-1")]);
    var plain = lp(body);
    var enc = concatBytes([teaPkt(plain, KW_GTEA), u32be(cksum(plain))]);
    for (var i = 0; i < enc.length; i++) enc[i] ^= CK_GXOR[i & 7];
    return toHex(enc).toUpperCase();
  }

  function makeCKey(channelId) {
    var ts = Math.floor(Date.now() / 1000);
    var guid = toHex(randBytes(16));
    var guard = ckGuard(ts, guid);
    var uid = toHex(randBytes(4)).toUpperCase();
    var body = concatBytes([
      fromHex("0000004200000004000004d2"),
      u32be(CK_PLATFORM),
      u32be(0),
      u32be(ts),
      lp("dcgh"),
      lp("_zj1A5Gh6QYcxWjIUGos2w=="),
      lp(CK_APPVER),
      lp(String(channelId)),
      lp(guid),
      u32be(1),
      u32be(1),
      lp(uid),
      lp("nil"),
      lp("57eab0c4-2c58-44c6-8ae9-dd2757525dc5"),
      lp("nil"),
      lp("v0.1.000"),
      lp("com.cctv.yangshipin.app.iphone"),
      lp(String(CK_PLATFORM)),
      lp("ex_json_bus"),
      lp("ex_json_vs"),
      lp(guard)
    ]);
    var lenH = new Uint8Array(2);
    new DataView(lenH.buffer).setUint16(0, body.length);
    var pkt = concatBytes([lenH, body]);
    pkt.set(u32be(cksum(pkt)), 18);
    var enc = concatBytes([teaPkt(pkt, KW_TEA), u32be(cksum(pkt))]);
    for (var i = 0; i < enc.length; i++) enc[i] ^= CK_XOR[i & 15];
    var b64 = b64encodeBytes(enc).replace(/\+/g, "_").replace(/\//g, "-").replace(/=+$/, "");
    var flowId = randomUUIDUpper() + "_" + CK_PLATFORM;
    return { cKey: "--01" + b64, guid: guid, ts: ts, flowId: flowId };
  }

  /* =====================================================================
     HTTP 请求与 bkliveinfo 取流
     ===================================================================== */
  function buildQuery(obj) {
    var keys = Object.keys(obj);
    var pairs = [];
    for (var i = 0; i < keys.length; i++) {
      var k = keys[i];
      pairs.push(encodeURIComponent(k) + "=" + encodeURIComponent(String(obj[k])));
    }
    return pairs.join("&");
  }

  function channelPic(ch) {
    return "https://live.fanmingming.cn/tv/" + encodeURIComponent(ch.slug.toUpperCase()) + ".png";
  }

  function toVodItem(ch) {
    var remarks = ch.group === "cctv" ? "央视高清" : (ch.group === "ws" ? "省级卫视" : "国际/教育");
    if (ch.slug.indexOf("4k") !== -1) remarks = "4K 超高清";
    if (ch.slug.indexOf("8k") !== -1) remarks = "8K 超高清";
    return {
      vod_id: ch.slug,
      vod_name: ch.name,
      vod_pic: channelPic(ch),
      vod_remarks: remarks
    };
  }

  function requestBkLive(ch, defn) {
    var t = makeCKey(ch.sid);
    var query = buildQuery({
      atime: "120",
      livepid: ch.pid,
      cnlid: ch.sid,
      appVer: CK_APPVER,
      app_version: "300090",
      caplv: "1",
      cmd: "2",
      defn: defn,
      device: "iPhone",
      encryptVer: "4.2",
      getpreviewinfo: "0",
      hevclv: "0",
      lang: "zh-Hans_CN",
      livequeue: "0",
      logintype: "1",
      nettype: "1",
      newnettype: "1",
      newplatform: String(CK_PLATFORM),
      platform: String(CK_PLATFORM),
      sdtfrom: "v3021",
      spacode: "23",
      spaudio: "1",
      spdemuxer: "6",
      spdrm: "2",
      spdynamicrange: "1",
      spflv: "1",
      spflvaudio: "1",
      sphdrfps: "60",
      sphttps: "1",
      spvcode: BK_H264_B64,
      spvideo: "4",
      stream: "1",
      system: "1",
      sysver: "ios18.2.1",
      uhd_flag: "0",
      cKey: t.cKey,
      guid: t.guid,
      fntick: String(t.ts),
      flowid: t.flowId,
      playbacktime: "0"
    });
    var url = "https://bkliveinfo.ysp.cctv.cn/?" + query;
    var res = req(url, {
      method: "GET",
      headers: {
        "User-Agent": "qqlive",
        "Accept": "application/json"
      },
      timeout: 8000
    });
    var body = res && res.content ? String(res.content) : "";
    if (!body) return { ok: false, err: "空响应" };
    var data;
    try {
      data = JSON.parse(body);
    } catch (e) {
      return { ok: false, err: "JSON解析失败" };
    }
    if (Number(data.iretcode) !== 0) {
      return { ok: false, code: Number(data.iretcode), err: data.errinfo || ("iretcode=" + data.iretcode) };
    }
    var urls = [];
    if (data.playurl) urls.push(String(data.playurl));
    var bu = data.backurl_list || data.backurlList || data.backurl;
    if (Array.isArray(bu)) {
      for (var i = 0; i < bu.length; i++) {
        var u = (typeof bu[i] === "string") ? bu[i] : (bu[i] && (bu[i].url || bu[i].playurl));
        if (u && urls.indexOf(String(u)) === -1) urls.push(String(u));
      }
    }
    if (!urls.length) return { ok: false, err: "未返回播放地址" };
    return { ok: true, urls: urls };
  }

  /* =====================================================================
     TVBox / 映匣 标准接口
     ===================================================================== */
  function init(ext) {
    return "";
  }

  function home(filter) {
    return JSON.stringify({
      class: [
        { type_id: "cctv", type_name: "央视频道" },
        { type_id: "ws", type_name: "省级卫视" },
        { type_id: "cgtn", type_name: "国际与教育" }
      ]
    });
  }

  function homeVod() {
    var list = [];
    for (var i = 0; i < CHANNELS.length && list.length < 18; i++) {
      list.push(toVodItem(CHANNELS[i]));
    }
    return JSON.stringify({ list: list });
  }

  function category(tid, pg, filter, extend) {
    var page = parseInt(pg, 10) || 1;
    var items = [];
    for (var i = 0; i < CHANNELS.length; i++) {
      if (CHANNELS[i].group === tid) items.push(toVodItem(CHANNELS[i]));
    }
    var list = (page === 1) ? items : [];
    return JSON.stringify({
      page: page,
      pagecount: 1,
      limit: items.length || 30,
      total: items.length,
      list: list
    });
  }

  function detail(ids) {
    var id = Array.isArray(ids) ? String(ids[0] || "") : String(ids || "");
    var ch = CH_MAP[id] || CHANNELS[0];
    var playUrl = [
      "原画 FHD$" + ch.slug + "|fhd",
      "超清 SHD$" + ch.slug + "|shd",
      "高清 HD$" + ch.slug + "|hd"
    ].join("#");
    return JSON.stringify({
      list: [{
        vod_id: ch.slug,
        vod_name: ch.name,
        vod_pic: channelPic(ch),
        type_name: ch.group === "cctv" ? "央视" : (ch.group === "ws" ? "卫视" : "国际/教育"),
        vod_remarks: "央视频原生 HLS",
        vod_content: "频道代码：" + ch.slug + " · cnlid：" + ch.sid + " · 实时签发原生直链播放（v" + VERSION + " · " + AUTHOR + "）",
        vod_play_from: "央视频原生",
        vod_play_url: playUrl
      }]
    });
  }

  function search(wd, quick, pg) {
    var kw = String(wd || "").trim().toLowerCase();
    var list = [];
    for (var i = 0; i < CHANNELS.length; i++) {
      var ch = CHANNELS[i];
      if (!kw || ch.name.toLowerCase().indexOf(kw) !== -1 || ch.slug.indexOf(kw) !== -1) {
        list.push(toVodItem(ch));
      }
    }
    return JSON.stringify({
      page: 1,
      pagecount: 1,
      limit: list.length || 20,
      total: list.length,
      list: list
    });
  }

  function play(flag, id) {
    var raw = String(id || "");
    var parts = raw.split("|");
    var slug = parts[0] || "cctv1";
    var reqDefn = parts[1] || "fhd";
    var ch = CH_MAP[slug];
    if (!ch) {
      return JSON.stringify({ parse: 0, url: "", msg: "未知频道：" + slug });
    }
    var tiers = [reqDefn];
    var fallbacks = ["fhd", "shd", "hd"];
    for (var i = 0; i < fallbacks.length; i++) {
      if (tiers.indexOf(fallbacks[i]) === -1) tiers.push(fallbacks[i]);
    }
    var lastErr = "取流失败";
    for (var j = 0; j < tiers.length; j++) {
      var r = requestBkLive(ch, tiers[j]);
      if (r.ok && r.urls.length) {
        return JSON.stringify({
          parse: 0,
          url: r.urls[0],
          header: PLAY_HEADERS
        });
      }
      lastErr = r.err || lastErr;
      if (r.code === 5) break; // 版权地区限制无需重复降级试探
    }
    return JSON.stringify({
      parse: 0,
      url: "",
      msg: ch.name + "：" + lastErr
    });
  }

  var SPIDER = {
    init: init,
    home: home,
    homeVod: homeVod,
    category: category,
    detail: detail,
    search: search,
    play: play,
    isVideoFormat: function (url) { return /\.m3u8(\?|$)/i.test(String(url || "")); },
    manualVideoCheck: function () { return false; },
    __version: VERSION
  };

  var GLOBAL_OBJ = null;
  if (typeof globalThis !== "undefined") GLOBAL_OBJ = globalThis;
  else if (typeof self !== "undefined") GLOBAL_OBJ = self;
  else if (typeof global !== "undefined") GLOBAL_OBJ = global;
  else if (typeof window !== "undefined") GLOBAL_OBJ = window;
  if (!GLOBAL_OBJ) { try { GLOBAL_OBJ = Function("return this")(); } catch (e) { GLOBAL_OBJ = null; } }
  if (GLOBAL_OBJ) GLOBAL_OBJ.__JS_SPIDER__ = SPIDER;
  if (typeof module !== "undefined" && module && module.exports) module.exports = SPIDER;
})();
