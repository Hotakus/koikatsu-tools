# koikatsu-tools

离线脚本：解析恋活 / KKS 卡片、扫描 zipmod、检查依赖、校验完整性、解包与安装。

所有命令都是本地文件操作，不联网，便于测试。

## 项目架构

```mermaid
flowchart TB
    A[卡片 PNG] --> B[kktools card] --> C[ModID 依赖]
    M[mods 目录] --> D[kktools mods-index] --> E[guid 索引]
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
# 在项目根目录
kktools --help

# 解析一张卡
kktools card '.\卡.png'

# 扫描 mods 并检查卡片依赖
kktools mods-index --mods 'D:\Games\...\mods' --cache '.\mods_index_cache.json' --out '.\mods_index.json'
kktools deps '.\卡.png' --index '.\mods_index.json'
```

## 命令参考

所有子命令输出 JSON 到 stdout，可直接被脚本消费。

### 速查

| 命令 | 用途 | 示例 |
|------|------|------|
| `card` | 解析卡片信息 | `kktools card '.\卡.png'` |
| `mods-index` | 扫描 mods 建 guid 索引 | `kktools mods-index --mods 'D:\...\mods' --cache '.\index_cache.json' --out '.\index.json'` |
| `deps` | 检查卡片依赖 | `kktools deps '.\卡.png' --index '.\index.json'` |
| `verify` | 校验卡片/zipmod | `kktools verify '.\卡.png' '.\a.zipmod'` |
| `install` | 安装卡片与 zipmod | `kktools install --game 'D:\...' --cards '.\卡.png' --zipmods '.\a.zipmod' --dry-run` |
| `unpack` | 解包 zipmod/rar/7z | `kktools unpack '.\pack.zipmod' --dest '.\out'` |
| `benchmark` | 卡片库性能基准 | `kktools benchmark --sort ms_per_mb --order desc` |

### 1. `card` — 解析卡片

解析卡片 PNG：定位尾部 MessagePack 数据，列出 `lstInfo` 块，提取 ModID 依赖。

| 参数 | 说明 |
|------|------|
| `paths...` | 一个或多个卡片 PNG 路径 |
| `--payload` | 附加每个块的原始数据（hex 编码）与内嵌预览图 |

```powershell
kktools card '.\卡.png'
```

输出字段：`path`、`size`、`is_card`、`is_coordinate`、`blocks`（name/version/pos/size）、`mod_ids`。

### 2. `mods-index` — 建立 zipmod 索引

递归扫描 mods 目录中的 `.zipmod`，读取 manifest 建立 `guid → 文件` 索引；缓存按（路径、大小、mtime）增量更新，未变化的文件不重读。

| 参数 | 说明 |
|------|------|
| `--mods DIR` | mods 根目录（必填） |
| `--cache FILE` | 缓存文件（必填，用于加速后续扫描） |
| `--out FILE` | 输出 guid 索引 JSON，供 `deps` / `install` 使用 |

```powershell
kktools mods-index --mods 'D:\Games\...\mods' --cache '.\mods_index_cache.json' --out '.\mods_index.json'
```

输出字段：`scanned`（本次新读的 zipmod 数）、`guids`（索引条目数）。

### 3. `deps` — 检查卡片依赖

把卡片的 ModID 列表与索引比对，报告缺失项。

| 参数 | 说明 |
|------|------|
| `paths...` | 一个或多个卡片路径 |
| `--index FILE` | `mods-index --out` 生成的索引 JSON（必填） |

```powershell
kktools deps '.\卡.png' --index '.\mods_index.json'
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
| `--game DIR` | 游戏根目录（必填） |
| `--cards ...` | 卡片路径列表 |
| `--zipmods ...` | zipmod 路径列表 |
| `--index FILE` | 可选，检测同 guid 已装的旧版本 |
| `--policy` | 同名冲突策略：`skip`（默认）/ `overwrite` / `keep-both` |
| `--dry-run` | 只输出计划，不写文件 |

```powershell
kktools install --game 'D:\Games\...' --cards '.\卡.png' --zipmods '.\a.zipmod' --dry-run
```

幂等：目标文件已存在且 sha256 一致时标记 `already-installed`，不重复写入。

### 6. `unpack` — 解包

解压 zip / zipmod / pack（zipfile），以及 rar / 7z（Windows 自带 tar）。

| 参数 | 说明 |
|------|------|
| `archive` | 压缩包路径（必填） |
| `--dest DIR` | 解压目标目录（必填） |

```powershell
kktools unpack '.\pack.zipmod' --dest '.\out'
```

### 7. `benchmark` — 卡片库性能基准

对已安装的卡片库逐张计时并写 `results.md` / `results.csv`，评分与排序参数见 [Benchmark](#benchmark)。

```powershell
kktools benchmark --sort score --order asc --repeat 3
```

## 注意事项

> 卡片是“图片 + 内嵌预览图 + MessagePack 数据”结构，PNG 的 IEND 出现在文件中间，所以对卡片来说 `png_complete: false` 是正常的，应看 `card_complete`。

> 坐标卡没有 MessagePack 数据，靠文件里的 `KoiKatuClothes` 标记判定类型。

> 依赖只来自 `KKEx` 块的 `com.bepis.sideloader.universalautoresolver` 记录，卡片里其他字符串不参与比对。

> 第一次 `install` 前建议先加 `--dry-run` 检查落位。

## 测试

```powershell
python -m unittest discover -s tests -t .
```

38 个用例覆盖 msgpack 往返、卡片解析、依赖比对、安装规划、解包与评分排序，全部使用合成样本，不依赖游戏目录。

## Benchmark

对已安装的卡片库逐张计时，结果写入 `benchmarks/results.md` 与 `results.csv`：

```powershell
kktools benchmark --sort ms_per_mb --order desc
python benchmarks\benchmark.py --repeat 3
```

测 `card` / `deps` / `verify` / `install --dry-run`（逐卡），以及 `mods-index`（冷/热）与 `unpack`（全局）。`install` 只做规划，不写游戏目录。

游戏根目录的解析顺序：`--game` 参数 → 环境变量 `KKTOOLS_GAME` → 内置路径。换机器时 `set KKTOOLS_GAME=你的游戏目录` 即可不传参。

评分只看单位数据成本，不随卡片大小倾斜：

- `total` = 四项耗时之和（ms），参考列
- `ms/MB` = `total / 卡片大小`
- `Score` = `100 × (max_ratio − ratio) / (max_ratio − min_ratio)`，100 = 单位成本最低（效率最高）

| 参数 | 说明 |
|------|------|
| `--game DIR` | 游戏根目录；默认取环境变量 `KKTOOLS_GAME`，没有则用内置路径 |
| `--sort {score,total,ms_per_mb,size}` | 排序列，默认 `score` |
| `--order {asc,desc}` | 默认 `asc`，效率最差排最前 |
| `--repeat N` | 每项重复次数取中位，默认 3 |
| `--limit N` | 每类只取前 N 张 |
| `--out-dir DIR` | 输出目录，默认 `benchmarks/` |

## 待补（网络脚本，后续再做）

- `tg_fetch`：telegramdownload.org 两段式下载
- `tg_channel`：频道消息列表与组帖解析
- `kk_search`：KKDOC / KK Archive 搜索
