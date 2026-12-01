# 文件分类整理工具

把杂乱、多层嵌套的文件夹，按**文件类型**归入整齐的分类目录（图片 / 文档 / 视频 / 音频 / 代码 …），同时把文件名规范化：删掉特殊符号和中文标点、统一分隔符、扩展名小写；可选按 **MD5** 找出内容完全重复的文件。

纯 Python 标准库实现，单个 `organize.py` 即可运行，支持 **Windows、macOS、Linux**，提供预览、日志和回滚。

## 文件说明

| 文件 | 用途 |
| --- | --- |
| `organize.py` | 主程序，Windows / macOS / Linux 通用 |
| `整理文件.bat` | Windows 双击入口 |
| `organize.sh` | macOS / Linux 启动脚本 |
| `整理文件.command` | macOS 双击入口，内部调用 `organize.sh`，结束后停住窗口方便查看结果 |

## 快速开始

### Windows

**方式一：双击（推荐给日常使用）**

1. 双击 `整理文件.bat`；
2. 把要整理的文件夹拖进窗口（或粘贴路径后回车）；
3. 程序先打印分类统计、重命名和重复文件计划，确认后输入 `y` 回车才真正开始（默认同时做 MD5 去重，重复项移入 `_重复文件/`）。

**方式二：命令行**

```powershell
# 1. 先预览，不改动任何文件
python organize.py "D:\下载"

# 2. 确认无误后执行
python organize.py "D:\下载" --apply
```

### macOS / Linux

首次使用先确保脚本有执行权限（从压缩包解压后可能丢失）：

```bash
chmod +x organize.sh 整理文件.command
```

交互式使用（把文件夹拖进终端窗口，或粘贴路径后回车）：

```bash
./organize.sh
```

也可以直接指定文件夹，或改用命令行：

```bash
./organize.sh ~/Downloads

# 等价于：
python3 organize.py "~/Downloads" --apply --dedupe
```

macOS 还可以在 Finder 里双击 `整理文件.command`，然后在终端窗口里把文件夹拖进来回车。若被 Gatekeeper 拦截，右键 →「打开」，或执行一次：

```bash
xattr -d com.apple.quarantine 整理文件.command
```

Linux 各文件管理器对 `.sh` 的双击行为不统一，建议在终端运行 `./organize.sh`；也可以在文件管理器里把它设置为「在终端中运行」。

启动脚本默认等价于 `python3 organize.py <文件夹> --apply --dedupe --interactive`，仍然会先预览、输入 `y` 确认后才执行。

整理前后的效果大致是：

```
整理前                       整理后
~/Downloads/                 ~/Downloads/
  ├─ 新建文件夹/               ├─ 图片/
  │    ├─ a.jpg                │    ├─ a.jpg
  │    └─ 项目/b.docx          │    ├─ b.png
  ├─ 图片/c.png                │    └─ c.png
  └─ d.mp4                     ├─ 文档/
                               │    ├─ b.docx
                               │    └─ d.pdf
                               ├─ 视频/
                               │    └─ d.mp4
                               └─ _organize_log_20261129_2130.csv
```

## 常用命令

以下示例使用 macOS / Linux 写法；Windows 下把 `python3` 换成 `python`，路径换成 `"D:\下载"` 即可。

```bash
# 先预览，不改动任何文件
python3 organize.py "~/Downloads"

# 复制而不移动（原文件保留，适合先试验一次）
python3 organize.py "~/Downloads" --apply --copy

# 保留原来的子目录层级：图片/2024/项目A/a.jpg
python3 organize.py "~/Downloads" --apply --keep-structure

# 分类下再按修改时间分年月：图片/2026年11月/
python3 organize.py "~/Downloads" --apply --date-folder year-month

# 整理完顺手清掉搬空的旧目录
python3 organize.py "~/Downloads" --apply --clean-empty

# 把整理结果统一放到别处（原目录只读不动）
python3 organize.py "~/Downloads" --apply --dest "~/归档"

# 不动原文件名，只按类型归类
python3 organize.py "~/Downloads" --apply --no-rename

# 用连字符分隔、文件名全小写
python3 organize.py "~/Downloads" --apply --separator - --lowercase

# 按 MD5 去重：重复文件移入 _重复文件/（默认，安全）
python3 organize.py "~/Downloads" --dedupe --apply

# 只报告重复，不动文件
python3 organize.py "~/Downloads" --dedupe --dedupe-action report

# 直接删除重复文件（需手动输入 DELETE 确认）
python3 organize.py "~/Downloads" --dedupe --dedupe-action delete --apply

# 排除某些目录/文件
python3 organize.py "~/Downloads" --apply --exclude "*临时*" --exclude "*.tmp"

# 后悔了：按日志回滚
python3 organize.py --undo "~/Downloads/_organize_log_20261129_213016.csv"

# 查看分类规则
python3 organize.py --list
```

## 启动脚本

| 脚本 | 行为 |
| --- | --- |
| `整理文件.bat` | Windows 双击入口；优先用 `python`，找不到时尝试 `py` 启动器；检查 Python ≥ 3.8 |
| `organize.sh` | 不带参数时进入交互模式；带文件夹参数时直接整理该文件夹，附加选项（如 `--no-rename`）会一并传给 `organize.py`；第一个参数以 `-` 开头时原样透传（如 `./organize.sh --list`） |
| `整理文件.command` | macOS 双击入口，内部调用 `organize.sh`，结束后停住窗口方便查看结果 |

`organize.sh` 会自动寻找 `python3` 或 `python`，也可以用环境变量指定解释器：

```bash
PYTHON=/usr/local/bin/python3 ./organize.sh
```

## 参数

| 参数 | 说明 |
| --- | --- |
| `target` | 要整理的文件夹路径 |
| `--apply` | 真正执行；不加时只预览 |
| `--yes` | 跳过二次确认（脚本化时用） |
| `--copy` | 复制而不是移动，源文件保留 |
| `--dest PATH` | 分类目录的位置，默认是被整理目录本身 |
| `--keep-structure` | 保留原有子目录层级 |
| `--date-folder {none,year,year-month}` | 分类下再按修改时间分年/年月 |
| `--clean-empty` | 整理后删除已空的目录 |
| `--no-rename` | 保留原始文件名（默认会规范化重命名） |
| `--separator {_|-|space|none}` | 空格换成什么，默认 `_` |
| `--lowercase` | 文件名统一转小写 |
| `--max-name-length N` | 文件名主体最大长度，默认 120 |
| `--dedupe` | 按 MD5 去重 |
| `--dedupe-action {move,delete,report}` | 重复文件处理：移走（默认）/ 删除 / 只报告 |
| `--dedupe-keep {oldest,newest,shortest}` | 保留哪一份：最早（默认）/ 最新 / 路径最短 |
| `--dedupe-min-size N` | 小于该字节的文件不参与去重，默认 1（跳过空文件） |
| `--skip-hidden` | 跳过 `.` 开头的隐藏文件和目录 |
| `--exclude PATTERN` | 额外排除，支持 `*` 通配，可重复 |
| `--verbose` | 打印全部明细 |
| `--allow-root` | 允许对磁盘根目录操作（默认拒绝） |
| `--interactive` | 没有给出路径时交互式询问（启动脚本使用） |
| `--undo LOG` | 按日志回滚上一次移动 |
| `--list` | 打印分类规则 |

## 文件名规范化规则

默认在整理的同时重命名，规则是「删符号、统分隔、限长度」：

| 处理 | 示例 |
| --- | --- |
| 删除英文特殊符号 | `报告(终版)!.docx` → `报告终版.docx` |
| 删除中文标点 | `“重要”说明：v1.2.txt` → `重要说明v1.2.txt` |
| 删除 emoji 等符号 | `🎉庆祝 2026.mp4` → `庆祝_2026.mp4` |
| 空格统一成分隔符 | `我的 报告.docx` → `我的_报告.docx` |
| 合并重复分隔符 | `a___b.txt` → `a_b.txt` |
| 去掉首尾杂符，空名兜底 | `___---.txt` → `未命名.txt` |
| 全角转半角 | `ＡＢＣ１２３.txt` → `ABC123.txt` |
| 扩展名统一小写 | `照片 (1).JPG` → `照片_1.jpg` |
| 避开 Windows 保留名 | `CON.exe` → `_CON.exe` |
| 超长截断 | 主体超过 120 字符自动截断，扩展名保留 |
| 单级文件名超长截断 | macOS / Linux 按 **255 字节**上限裁剪（中文约 85 字） |

保留的字符：中文、英文字母、数字、`.`、`-`、`_`；隐藏文件开头的点也会保留（如 `.gitignore`）。

重命名后如果和目录里已有文件撞名，会自动加 `_1`、`_2`；重命名结果会写进日志，`--undo` 能连原文件名一起还原。只改大小写的重命名（`Photo.JPG` → `Photo.jpg`）在 macOS / Windows 上也能正确识别，不会误加 `_1`。

## 重复文件去重（MD5）

加 `--dedupe` 才会启用。流程是：先按文件大小分桶，只有大小相同的才算 MD5（内容只要一个字节不同，大小就可能不同，避免全盘无脑哈希），再按 MD5 分组，同组视为内容完全相同。

- **默认保留哪一份**：修改时间最早的那份（一般是“原件”），可用 `--dedupe-keep newest|shortest` 改。
- **默认怎么处理重复**：移入 `_重复文件/时间戳/原相对路径`，不删任何东西；确认无误后自己清空这个目录即可。该目录下次扫描会自动排除。
- **`--dedupe-action report`**：只列出重复，不动文件，适合先摸底。
- **`--dedupe-action delete`**：直接删除，执行前必须手动输入 `DELETE` 才继续，日志里单独标记 `delete`，这类记录无法回滚。
- **空文件默认跳过**：0 字节文件彼此“一样”但没有意义，`--dedupe-min-size 0` 可把空文件也纳入。
- **计算进度实时显示**：格式为 `MD5 完成数/总数 百分比 已读/总量 速度 当前文件名`；在终端里单行原地刷新，重定向到文件时按每 10% 输出一行。
- **复制模式下只报告**：`--copy --dedupe` 不会删源文件，也不会把重复内容再复制一份。

重复文件会被排除在归类计划之外，不会既归类又去重。归类和去重写在同一个日志里，`--undo` 一次全部还原（删除操作除外）。

## 分类规则

| 分类 | 包含扩展名（示例） |
| --- | --- |
| 图片 | jpg jpeg png gif bmp webp svg heic psd ai raw |
| 视频 | mp4 mkv avi mov wmv flv webm m4v mpg ts rmvb |
| 音频 | mp3 wav flac aac ogg m4a wma ape opus |
| 文档 | doc docx txt md rtf odt pdf epub mobi tex log |
| 表格 | xls xlsx xlsm csv tsv ods |
| 演示文稿 | ppt pptx pps odp key |
| 压缩包 | zip rar 7z tar gz bz2 xz iso |
| 安装包 | exe msi msix dmg pkg deb rpm apk ipa |
| 代码 | py js ts java c cpp cs go rs sh ps1 bat sql html json yml |
| 字体 | ttf otf woff woff2 fon |
| 数据与模型 | db sqlite mdb bin pkl h5 onnx pt safetensors parquet npy |
| 其他 | 未匹配到以上类型的文件 |

要加新类型，直接改 `organize.py` 顶部的 `CATEGORY_RULES`，格式为 `("分类名", {".扩展名", ...})`。

## 安全设计

- **默认只预览**：不加 `--apply` 绝不会动文件。
- **执行前二次确认**：会先打印统计和明细，输入 `y` 才执行。
- **永不覆盖同名文件**：目标已存在时自动改名为 `原名_1.ext`、`原名_2.ext`；在大小写不敏感的文件系统（Windows / macOS）上也能正确区分。
- **默认不动工程和系统目录**：
  - 各平台通用：`.git`、`.svn`、`node_modules`、`__pycache__`、`.venv`、`_重复文件` 等；
  - Windows：`$RECYCLE.BIN`、`System Volume Information`、`Windows`、`Program Files` 等；
  - macOS：`.Trash`、`.Trashes`、`.Spotlight-V100`、`.fseventsd`、`.TemporaryItems` 等；
  - Linux：`lost+found`。

  这些名称在所有平台都会排除，整理外接盘 / 双系统挂载盘时同样生效。
- **自动跳过元数据文件**：`.DS_Store`、`._*`（AppleDouble）、`Thumbs.db`、`desktop.ini`。
- **不拆散 macOS 包**：`.app`、`.appex`、`.bundle`、`.framework`、`.plugin`、`.photoslibrary`、`.xcodeproj`、`.xcworkspace` 等目录整体跳过，避免把程序内部的文件搬走。
- **跳过特殊文件**：符号链接、FIFO、套接字、设备文件都不会被移动或读取。
- **`--clean-empty` 也遵守排除规则**：不会清理 `.git`、`node_modules`、`.app` 包等目录里的空子目录。
- **每次执行都写日志**：`_organize_log_时间.csv` 记录每个文件的来源与去向（含改名后的路径），`--undo` 可逐条还原原始路径和文件名。
- **可重复运行**：已经在正确分类目录里的文件会被识别并跳过，不会越整理越乱。
- **拒绝磁盘根目录**：避免 `/`、`D:\` 这种范围失控的操作，除非显式 `--allow-root`。
- **单文件失败不影响整体**：出错的文件记入日志并继续，最后汇总成功/失败数量；无权限进入的目录也会记录（`--verbose` 查看）。
- **去重默认不删文件**：重复项移入 `_重复文件/` 回收区；删除模式必须手动输入 `DELETE` 口令，且日志会标明这部分无法回滚。

## 跨平台说明

- **Python 版本**：需要 Python 3.8 以上。Windows 通常命令是 `python`，macOS / Linux 通常是 `python3`；启动脚本会自动寻找可用的解释器。
- **路径写法**：三个平台都支持 `~` 展开；含空格的路径请加引号。macOS / Linux 的终端拖入路径会自动转义空格，程序能正确还原。
- **文件名长度**：Windows 单级文件名上限 255 个字符；macOS / Linux 上限 255 个**字节**，一个中文占 3 字节。程序会按当前平台自动截断并保留扩展名。
- **大小写**：Windows / macOS 默认不区分大小写，Linux 区分。程序统一按不区分大小写规划目标名，整理结果跨平台复制也不会撞名。
- **换行符**：`.gitattributes` 已固定 `*.bat` / `*.cmd` 使用 CRLF、`*.sh` / `*.command` / `*.py` 使用 LF，避免脚本在另一平台无法运行。
- **权限**：从压缩包或 Windows 解压后，`.sh` / `.command` 可能丢失执行权限，执行一次 `chmod +x organize.sh 整理文件.command` 即可。

## 常见问题

- **双击 .bat 提示“命令语法不正确 / 此时不应有…”**：这是批处理文件被保存成了 UTF-8 + LF 换行导致的，cmd 只认 CRLF。当前 `整理文件.bat` 已改为纯 ASCII + CRLF（中文提示全部由 Python 输出），`.gitattributes` 也会保持 CRLF；如需自己改动，务必保持这个格式。
- **Windows 提示 `Python 3.8+ was not found in PATH`**：安装 Python 时勾选 “Add python.exe to PATH”，或改用 `py` 启动器。
- **macOS / Linux 提示 `Permission denied`**：执行 `chmod +x organize.sh 整理文件.command`，或改用 `sh organize.sh`。
- **macOS 提示“无法打开，因为无法验证开发者”**：右键点击 `整理文件.command` →「打开」，或在终端执行 `xattr -d com.apple.quarantine 整理文件.command`。
- **macOS 读取下载/桌面/文档目录被拒绝**：到「系统设置 → 隐私与安全性 → 完全磁盘访问权限」或「文件与文件夹」中，给所用的终端（Terminal / iTerm）授权；被拒绝的目录会记录为跳过，不会中断整理。
- **Linux 双击 `.sh` 没有运行**：不同文件管理器行为不同，请在终端执行 `./organize.sh`，或把脚本配置为「在终端中运行」。
- **提示 `$'\r': command not found` 或 `bad interpreter`**：脚本被保存成了 CRLF。执行 `sed -i 's/\r$//' organize.sh`（macOS 用 `sed -i '' 's/\r$//' organize.sh`）转换即可。
- **窗口一闪而过看不到结果**：Windows 脚本末尾有 `pause`，正常会停住；若仍闪退，在命令行里执行同样的命令查看报错。macOS 的 `.command` 也会在结束时等待回车。
- **整理后找不到文件**：确认根目录下多出了 `图片/`、`文档/` 等分类目录；同名的旧文件会被改成 `_1`、`_2` 后缀。
- **文件名变短了**：超过平台限制（macOS / Linux 255 字节，Windows 255 字符）会自动截断，扩展名会保留。

## 注意事项

- 需要 Python 3.8 以上；Windows 用 `python`，macOS / Linux 用 `python3`。
- 移动操作在同一磁盘内是秒级改名；跨磁盘（如 `--dest` 指向别的盘）会实际复制，大文件会慢一些，且中途取消可能留下不完整文件。
- 被其他程序占用（Windows）或没有权限（macOS / Linux）的文件会移动失败，日志里标记为 `fail`，处理后重跑即可。
- `--copy` 模式每次运行都会再复制一份（重名会加 `_1`），只适合验证效果；确认没问题再改用移动模式。
- 整理前如果特别重要的资料，建议先做一次备份，或在预览阶段仔细看明细。
- `--dedupe` 会计算 MD5，文件多或体积大时（尤其机械硬盘）需要一些时间；先按大小分桶，只对同大小文件算哈希，能省掉大部分开销。
- 去重按内容判断，不看文件名；文件名不同但内容完全一样也会被算作重复。
