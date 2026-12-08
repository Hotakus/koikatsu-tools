# koikatsu-tools

离线脚本：解析恋活 / KKS 卡片、扫描 zipmod、检查依赖、校验完整性、解包与安装。

除 `search`、`download` 外，所有命令都是本地文件操作，不联网，便于测试；`search` 与 `download` 是联网命令，单独走 `net.py` 传输层。

## 项目架构

```mermaid
flowchart TB
    A[卡片 PNG] --> B[kktools card] --> C[ModID 依赖]
    M[mods 目录] --> D[kktools index] --> E[guid 索引]
    C --> F[kktools deps]
    E --> F
    F --> G{有缺失?}
    G -- 是 --> H[补装缺失 mod]
    G -- 否 --> I[检查通过]
    A --> J[kktools install]
    H --> J
    P[zipmod / 压缩包] --> J
    J --> K[游戏目录]
```

## 快速开始

```powershell
# 1) 只设置一次：让 kktools 记住游戏目录
kktools set-game-dir 'D:\Games\[ScrewThisNoise] Koikatsu Sunshine EX BetterRepack R13'

# 2) 建 zipmod 索引（省略目录 = <游戏目录>\mods）
kktools index --out .\mods_index.json

# 3) 看卡用了哪些 mod、有没有缺
kktools card '.\卡.png'
kktools deps '.\卡.png' --read-index .\mods_index.json
```

## 命令参考

所有子命令输出 JSON 到 stdout，可直接被脚本消费。所有命令不带参数时打印帮助与用法示例（如 `kktools`、`kktools index`），不再直接抛英文错误。

### 速查

| 命令 | 用途 | 示例 |
|------|------|------|
| `card` | 解析卡片信息 | `kktools card '.\卡.png'` |
| `index` | 扫描 mods 建 guid 索引 | `kktools index --out '.\index.json'` |
| `deps` | 检查卡片依赖 | `kktools deps '.\卡.png' --read-index '.\index.json'` |
| `verify` | 校验卡片/zipmod | `kktools verify '.\卡.png' '.\a.zipmod'` |
| `install` | 安装卡片与 zipmod | `kktools install --cards '.\卡.png' --zipmods '.\a.zipmod' --dry-run` |
| `unpack` | 解包 zipmod/rar/7z | `kktools unpack '.\pack.zipmod' --dest '.\out'` |
| `search` | 在线检索 KK Archive / BepisDB / KKDOC | `kktools search '葛城'` |
| `download` | 下载搜索结果里的链接 | `kktools download 'https://t.me/KKDOC/3249'` |
| `benchmark` | 卡片库性能基准 | `kktools benchmark --sort ms_per_mb --order desc` |
| `set-game-dir` | 记住默认游戏根目录 | `kktools set-game-dir 'D:\Games\...'` |
| `config` | 打印当前配置 | `kktools config` |
| `clean` | 清理下载文件 | `kktools clean --yes` |

### 1. `card` — 解析卡片

解析卡片 PNG：定位尾部 MessagePack 数据，列出 `lstInfo` 块，提取 ModID 依赖。

| 参数 | 说明 |
|------|------|
| `paths...` | 一个或多个卡片 PNG 路径 |
| `--payload` | 附加每个块的原始数据（hex 编码）与内嵌预览图 |

```powershell
kktools card '.\卡.png'
kktools card '.\卡A.png' '.\卡B.png'
```

输出字段：`path`、`size`、`is_card`、`is_coordinate`、`blocks`（name/version/pos/size）、`mod_ids`。

### 2. `index` — 建立 zipmod 索引

递归扫描 mods 目录中的 `.zipmod`，读取 manifest 建立 `guid → 文件` 索引；缓存按（路径、大小、mtime）增量更新，未变化的文件不重读。

| 参数 | 说明 |
|------|------|
| `<dir>` | mods 根目录（可选；省略时用 `<set-game-dir 目录>\mods`） |
| `--out FILE` | 输出 guid 索引 JSON（必填），供 `deps` / `install` 使用 |
| `--cache FILE` | 增量缓存文件，默认 `<dir>\.kktools-cache.json` |

```powershell
# 用已设置的游戏目录（mods 自动取 <游戏目录>\mods）
kktools index --out '.\mods_index.json'

# 或显式指定 mods 目录
kktools index 'D:\Games\...\mods' --out '.\mods_index.json'
```

输出字段：`scanned`（本次新读的 zipmod 数）、`guids`（索引条目数）。目录不存在或传了文件时直接报错。

### 3. `deps` — 检查卡片依赖

把卡片的 ModID 列表与索引比对，报告缺失项。

| 参数 | 说明 |
|------|------|
| `paths...` | 一个或多个卡片路径 |
| `--read-index FILE` | `index --out` 生成的索引 JSON（必填） |

```powershell
kktools deps '.\卡.png' --read-index '.\mods_index.json'
kktools deps '.\卡A.png' '.\卡B.png' --read-index '.\mods_index.json'
```

输出字段：每张卡 `total` / `present` / `missing`，整体 `ok`（全部无缺失时为 `true`）。

### 4. `verify` — 校验文件

自动判定类型：带卡片数据的 PNG 走卡片校验，其余走 zipmod 校验。

| 参数 | 说明 |
|------|------|
| `paths...` | 一个或多个文件（卡片或 zipmod） |

```powershell
kktools verify '.\卡.png' '.\a.zipmod'
```

卡片输出：`png_complete`、`card_complete`、`sha256`；zipmod 输出：`zip_ok`、`manifest`（guid/name/version/author）、`sha256`。

### 5. `install` — 安装卡片与 zipmod

规划并落地安装：

| 类型 | 目标目录 |
|------|----------|
| 角色卡 | `UserData/chara/female` |
| 坐标卡（含 `KoiKatuClothes` 标记） | `UserData/coordinate` |
| zipmod | `mods/Sideloader Modpack/<author>/` |

| 参数 | 说明 |
|------|------|
| `--game DIR` | 游戏根目录；省略时用 `set-game-dir` 保存的目录 |
| `--cards ...` | 卡片路径列表 |
| `--zipmods ...` | zipmod 路径列表 |
| `--read-index FILE` | 可选，检测同 guid 已装的旧版本 |
| `--policy` | 同名冲突策略：`skip`（默认）/ `overwrite` / `keep-both` |
| `--dry-run` | 只输出计划，不写文件 |

```powershell
# 先看它会做什么（不写文件）
kktools install --cards '.\卡.png' --zipmods '.\a.zipmod' --dry-run

# 确认后真正执行（游戏目录来自 set-game-dir）
kktools install --cards '.\卡.png' --zipmods '.\a.zipmod'
```

幂等：目标文件已存在且 sha256 一致时标记 `already-installed`，不重复写入。

装过 zipmod 后会自动重建 guid 索引（增量缓存，通常秒级）：传了 `--read-index` 就同步重写该文件，输出里附带 `index_refreshed`（path/scanned/guids），随后 `deps` 立刻反映新装内容；`--dry-run` 不重建。

### 6. `unpack` — 解包

解压 zip / zipmod / pack（zipfile），以及 rar / 7z（Windows 自带 tar）。

| 参数 | 说明 |
|------|------|
| `archive` | 压缩包路径（必填） |
| `--dest DIR` | 解压目标目录（必填） |

```powershell
kktools unpack '.\pack.zipmod' --dest '.\out'
```

### 7. `search` — 在线检索

在线搜索 KK Archive 与 KKDOC 频道（唯一联网命令，磁盘类命令仍全部离线）。

| 参数 | 说明 |
|------|------|
| `query` | 搜索词（必填） |
| `--source NAME` | 搜索源：`all` 或 `sources.json` 里的源名，默认 `all` |
| `--limit N` | 结果条数上限，默认 20 |

```powershell
kktools search 'Firefly'
kktools search '葛城' --source kkdoc
```

- `kkarchive`：KK Archive 共享 mod 索引（`mod_library?q=`，按 mod 名 / guid / 作者搜索），条目带 `title/author/guid/file/url`
- `bepisdb`：BepisDB（`api/frontend/search?name=`），条目带 `title/author/card_type/file_size/downloads/featured/date/url`
- `kkdoc`：KKDOC 频道（`t.me/s/KKDOC?q=`），按其文件标题搜索，条目带 `title/size/date/url`（`https://t.me/KKDOC/<消息号>`，可继续用下载命令取文件）

搜索源配置在项目根目录的 `sources.json`，每个源是一组 `{url, parser}`：`url` 用 `{query}` / `{limit}` 占位，`parser` 指向 `kt/kksearch.py` 里的解析器（`mod_library` / `tg_document` / `bepisdb`）。新增站点先加 JSON；页面结构不同时再补一个解析器。

目前收录 3 个可直接取数的源：`kkarchive`（mod 库直链）、`bepisdb`（JSON 接口）、`kkdoc`（频道文件）。导出型/中转站（koikatu-3dcg、koikatsu-info）和需登录的论坛（kknow、cetol）已从配置移除，需要时按上面的条目格式加回。

`all` 模式按 `sources.json` 里的顺序分层合并：`kkarchive`（mod 库，版本最权威）→ `bepisdb`（镜像站，带下载量/featured）→ `kkdoc`（频道发布，补最新/冷门）；同一源内保持该站自己的排序，不跨层重排，结果按 url 去重。默认 `--limit 20`。

`bepisdb` 走站内 JSON 接口 `https://db.bepis.moe/api/frontend/search?name=...`，绕开年龄门（ALTCHA 只用于上传/评论），返回卡名、作者、类型、下载量。

该站的卡片库（`/contents`）没有 URL 直达的全文搜索，只有分类筛选，所以 `search` 不覆盖卡片搜索。

### 8. `download` — 下载搜索结果文件

拿 `search` 结果里的链接（或手贴的链接）直接取文件，按域名分派：

```powershell
kktools download 'https://t.me/KKDOC/3249' --out-dir '.\downloads'
kktools download 'https://db.bepis.moe/koikatsu/view/402685'
kktools download 'https://koikatsucards.com/mod_library/8156-makise-fireflyc1'
```

| 链接 | 行为 | 校验 |
|---|---|---|
| `t.me/<频道>/<消息>` | 走镜像链：`telegramdownload.org` → `tg.i-c-a.su` 依次尝试 | 文件大小与镜像声明一致 |
| `db.bepis.moe/<site>/view/<id>` | 先查卡片 API，再下 `/card/full/<type>_<id>` | sha256 与 API 的 `sha256CardHash` 比对 |
| `koikatsucards.com/mod_library/<slug>` | 抓详情页里的 TG 下载链接再走镜像 | 同 t.me |

- 只接受白名单域名（t.me、telegramdownload.org、tg.i-c-a.su、db.bepis.moe、koikatsucards.com），其余直接拒绝
- 默认落到项目下 `downloads/`，`--out-dir` 可改；目标文件已存在时报错，加 `--overwrite` 覆盖
- 先写 `.part` 再改名，中断不会留下半截文件
- 组消息（一条消息多文件）目前只取第一个；`--mirror` 可指定单一镜像

### 9. `benchmark` — 卡片库性能基准

对已安装的卡片库逐张计时并写 `results.md` / `results.csv`，评分与排序参数见 [Benchmark](#benchmark)。

```powershell
kktools benchmark --sort score --order asc --repeat 3
```

### 10. `set-game-dir` / `config` — 默认游戏目录

一次设置，之后 `install` / `index` / `benchmark` 都可省略游戏目录：

```powershell
kktools set-game-dir 'D:\Games\[ScrewThisNoise] Koikatsu Sunshine EX BetterRepack R13'
kktools config
```

配置保存在程序目录的 `config.json`（已加入 `.gitignore`，不入库）。`set-game-dir` 校验目录存在；目录里没有 `UserData/` 或 `mods/` 时给出警告。

### 11. `clean` — 清理下载文件

清理 `downloads/` 下 `download` 下载的文件；默认只列出，`--yes` 才删除：

```powershell
kktools clean --dry-run          # 列出将删除的文件与大小
kktools clean --yes              # 真正删除
kktools clean --yes --benchmarks # 连同 benchmark 的 results.md/csv 一起删
```

| 参数 | 说明 |
|------|------|
| `--dir DIR` | 下载目录，默认程序目录下的 `downloads/` |
| `--dry-run` | 只列出（默认行为，可省略） |
| `--yes` | 确认删除 |
| `--benchmarks` | 同时删除 `benchmarks/results.md` 与 `results.csv` |

只清理工具产物，不触碰 `UserData/`、`mods/`、`sources.json`。

## 注意事项

> 卡片是“图片 + 内嵌预览图 + MessagePack 数据”结构，PNG 的 IEND 出现在文件中间，所以对卡片来说 `png_complete: false` 是正常的，应看 `card_complete`。

> 坐标卡没有 MessagePack 数据，靠文件里的 `KoiKatuClothes` 标记判定类型。

> 依赖只来自 `KKEx` 块的 `com.bepis.sideloader.universalautoresolver` 记录，卡片里其他字符串不参与比对。

> 第一次 `install` 前建议先加 `--dry-run` 检查落位。

## 测试

```powershell
python -m unittest discover -s tests -t .
```

71 个用例覆盖 msgpack 往返、卡片解析、依赖比对、安装规划、解包、评分排序、配置读写、在线检索解析、下载分发与清理，全部使用合成样本，不依赖游戏目录。

## Benchmark

对已安装的卡片库逐张计时，结果写入 `benchmarks/results.md` 与 `results.csv`：

```powershell
# 默认：用 set-game-dir 的目录，评分升序（效率最差在前）
kktools benchmark

# 按单位成本排序，只看每类前 10 张
kktools benchmark --sort ms_per_mb --order desc --limit 10
```

也可直接跑脚本入口：`python benchmarks\benchmark.py --repeat 3`。

测 `card` / `deps` / `verify` / `install --dry-run`（逐卡），以及 `index`（冷/热）与 `unpack`（全局）。`install` 只做规划，不写游戏目录。

游戏根目录的解析顺序：`--game` 参数 → `set-game-dir` 保存的目录 → 环境变量 `KKTOOLS_GAME`；三者都没有时报错并提示先执行 `set-game-dir`，换机器时先跑 `kktools set-game-dir 你的游戏目录` 即可不传参。

评分只看单位数据成本，不随卡片大小倾斜：

- `total` = 四项耗时之和（ms），参考列
- `ms/MB` = `total / 卡片大小`
- `Score` = `100 × (max_ratio − ratio) / (max_ratio − min_ratio)`，100 = 单位成本最低（效率最高）

| 参数 | 说明 |
|------|------|
| `--game DIR` | 游戏根目录；默认取 `set-game-dir` 保存的目录，其次环境变量 `KKTOOLS_GAME`；都没有时报错 |
| `--sort {score,total,ms_per_mb,size}` | 排序列，默认 `score` |
| `--order {asc,desc}` | 默认 `asc`，效率最差排最前 |
| `--repeat N` | 每项重复次数取中位，默认 3 |
| `--limit N` | 每类只取前 N 张 |
| `--out-dir DIR` | 输出目录，默认 `benchmarks/` |

## License

AGPL-3.0（GNU Affero General Public License v3.0，见 [LICENSE](LICENSE)）。修改并分发本工具、或将其作为网络服务提供时，必须同样开源。游戏资源（卡片、模型、贴图）的版权归各自作者，不在本协议范围内。

## 待补（网络脚本，后续再做）

- `tg_channel`：频道消息列表与组帖解析
