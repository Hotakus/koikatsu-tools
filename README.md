# koikatsu-tools

离线脚本：解析恋活 / KKS 卡片、扫描 zipmod、检查依赖、校验完整性、解包与安装。

所有命令都是本地文件操作，不联网，便于测试。

## 结构

```
kktools/
  msgpack_ext.py  MessagePack 解码/编码（仅覆盖卡片用到的子集）
  card.py         卡片解析：lstInfo 块、ModID 依赖、预览图
  verify.py       完整性：PNG / 卡片 / zipmod、sha256
  mods_index.py   mods 目录扫描 + (path,size,mtime) 缓存
  deps.py         卡片依赖 vs 已装 zipmod
  install.py      卡片与 zipmod 落位规划、幂等安装
  unpack.py       zip / rar / 7z / pack 解包
  cli.py          统一命令行入口
tests/            标准库 unittest 测试（无第三方依赖）
```

## 用法

根目录的 `kktools.cmd` 是统一入口，可在任意目录调用（自动切到脚本目录）：

```powershell
kktools --help

# 解析卡片（输出块、ModID 依赖）
kktools card '...\卡.png'

# 扫描 mods 建立 guid 索引（带缓存）
kktools mods-index --mods 'D:\Games\...\mods' --cache '.\mods_index_cache.json' --out '.\mods_index.json'

# 检查卡片依赖
kktools deps '...\卡.png' --index '.\mods_index.json'

# 校验文件
kktools verify '...\卡.png'

# 安装规划（dry-run）与安装
kktools install --game 'D:\Games\...' --cards '...\卡.png' --zipmods '...\a.zipmod' --dry-run
```

## 测试

```powershell
python -m unittest discover -s tests -t .
```

## 待补（网络脚本，后续再做）

- `tg_fetch`：telegramdownload.org 两段式下载
- `tg_channel`：频道消息列表与组帖解析
- `kk_search`：KKDOC / KK Archive 搜索
