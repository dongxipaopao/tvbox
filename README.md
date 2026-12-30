# tvbox — 影匣 py 源订阅

## 订阅地址（影匣里添加订阅用这个）

```
https://dongxipaopao.github.io/tvbox/subpy.json
```

备用（jsdelivr / GitHub raw，CDN 可能有缓存延迟）：

```
https://cdn.jsdelivr.net/gh/dongxipaopao/tvbox@main/subpy.json
https://raw.githubusercontent.com/dongxipaopao/tvbox/main/subpy.json
```

在影匣里订阅上面的地址即可导入全部 py 源；仓库更新后在影匣里刷新订阅，新源自动导入。

## 源名 ↔ 文件对照

| 源名 | 文件 | key |
|---|---|---|
| 欧歌 | `py/og.py` | `og` |
| 多多 | `py/dd.py` | `dd` |
| 虎斑 | `py/hb.py` | `hb` |
| 玩偶 | `py/wo.py` | `wo` |
| 木偶 | `py/mo.py` | `mo` |
| 花卷 | `py/hj.py` | `hj` |
| 二小 | `py/ex.py` | `ex` |
| 快映 | `py/ky.py` | `ky` |
| 音乐MV | `py/mv.py` | `mv` |
| 555电影 | `py/555.py` | `555` |
| 聚合音乐 | `py/jh.py` | `jh` |
| 央视频 | `py/ys.js` | `ys` |

文件名规则：源名前两个字的拼音首字母（如欧歌 → `og.py`）。

## 以后加新 py 的流程

1. 把新 py 文件放进 `py/` 文件夹，文件名用源名前两个字的拼音首字母（如新源「某某」→ `py/mm.py`）。
2. 在根目录 `subpy.json` 的 `sites` 数组里加一条：`key` 用拼音简写、`name` 用中文源名、`type` 为 3、`api` 为 `https://dongxipaopao.github.io/tvbox/py/<简写>.py`，并带 `searchable/quickSearch/filterable` 为 1。
3. 提交后等 GitHub Pages 构建完成（一般 1 分钟左右），在影匣里刷新订阅，新源自动导入。
