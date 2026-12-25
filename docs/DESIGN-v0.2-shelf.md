# PocketRM v0.2 · 系统货架直出设计方案

> 目标：对照参考项目 [`easyrpg-banana`](https://github.com/xboo1985/easyrpg-banana)，把 PocketRM 从
> v0.1.1 的「Ports 单入口 + 脚本内选游戏」改造为 **BananaOS 原生系统货架**形态：游戏直接出现在
> 系统货架（与 GBA / NDS / EasyRPG 并列），选中即运行，无需先进 PocketRM 再选游戏。

## 1. v0.1.1 的现状与差距

| 维度 | v0.1.1（Ports 形态） | 目标 v0.2（货架形态） |
|---|---|---|
| 入口 | `roms/ports/PocketRM.sh`，Ports 菜单里一个磁贴 | 注册独立系统 `[rpgss]`，出现在主货架；另保留一个商店磁贴 |
| 游戏可见性 | 货架里看不到具体游戏，进端口后由脚本扫 `roms/rpgss/` | 每个游戏文件夹/压缩包都是货架条目，带封面 |
| 启动链路 | 端口脚本 → 选游戏 → `pocketrm-run.sh <目录>` | 货架条目 → `run = launch-game.sh %ROM%` → 直接运行 |
| 安装位置 | `roms/ports/PocketRM/` | `/data/store/apps/pocketrm/`（商店应用目录）+ `/data/store/tiles/` |
| 卸载 | 无正式卸载脚本，手工删 | `uninstall.sh` 幂等反向注册，保留游戏与存档 |
| 封面 | 仅端口磁贴一张图 | 每游戏一张 `media/box/<stem>.png`，缺封面由后台从游戏包解出标题画面缩放生成 |

## 2. 参考实现拆解（easyrpg-banana 的货架直出机制）

### 2.1 系统注册：`/data/banana/systems.conf`

掌机合并规则（文件头注释原文）：用户层 `systems.conf` 按段合并覆盖内置 `/etc/banana/systems.conf`，
菜单启动时由 `/usr/libexec/banana/systems-merge` 生成 `/run/banana/systems.conf`。可用键：

| 键 | 作用 |
|---|---|
| `name` | 货架上显示的系统名 |
| `maker` | 名称下方的出品方 |
| `folder` | `roms/` 下的子目录（默认=系统 id）；也可为绝对路径 |
| `ext` | 识别为游戏的文件扩展名 |
| `run` | 启动命令；`%ROM%` 为带引号的游戏路径，`%SYSTEM%` 为系统 id |
| `pick` | 启动前先跑的命令，打印一行作为最终 run 行（兜底用） |
| `perf` | 运行时钟档位：powersave / balanced / steady / performance / superdrastic |
| `always` | 无游戏时也常驻货架 |
| `flat` | 只扫目录本身，不扫子目录 |
| `changed` | 菜单启动、目录内容变化（拷贝静默后）时后台执行的命令（生成名称/封面） |
| `covers = own` | 系统自产封面，不从家庭服务器下载 |
| `display` | 游戏面向的屏幕类型：handheld / console（决定 LCD/CRT 着色器） |
| `aliases` | 服务器游戏目录可能用的其他名字 |

参考段（设备上已实际生效）：

```ini
[easyrpg]
name = EasyRPG (RPG Maker 2000/2003)
maker = EasyRPG
folder = easyrpg
ext = ldb zip lzh easyrpg squashfs sqsh
run = /data/store/apps/easyrpg/launch-game.sh %ROM%
perf = powersave
always = yes
```

### 2.2 商店应用目录与磁贴

- 应用本体：`/data/store/apps/<app>/`（运行时、脚本、资产、install/uninstall）
- 磁贴包装脚本：`/data/store/tiles/<Tile>.sh`，内容仅 `exec '<app>/launch.sh' "$@"`
- 磁贴封面：`/data/store/tiles/media/box/<Tile>.png`、`media/label/<Tile>.png`
- 商店磁贴由内置 `[storeapps]` 系统扫描 `/data/store/tiles` 的 `.sh` 列出

### 2.3 货架封面约定

- 路径：`roms/<folder>/media/box/<游戏文件名去扩展名>.png`
- banana-ui 按文件名 stem 匹配，先 png 后 jpg
- `changed` 命令在游戏增删后后台补画缺的封面；`covers = own` 阻止服务器封面覆盖
- 参考实现 `auto-cover.py`：读 System 的 `@title1_name` / `@title_name`，从游戏目录/zip 或
  `Game.rgss3a` 等加密档案里取 `Graphics/Titles*` 标题画面，缩放为 320×448 封面（同图模糊铺底）；
  纯标准库 + ctypes 调系统 SDL2_image/SDL2，无 PIL/ImageMagick/pip 依赖；找不到标题图的游戏不生成封面

### 2.4 启动链路（launch-game.sh）

1. 接收货架传入的 `%ROM%`（文件夹或归档）
2. 后台补一次自动封面（锁目录防并发、timeout 防卡死、丢弃输出，不阻塞启动）
3. 归档（zip）解包到可写缓存目录，按源文件 mtime+size 失效；只读源不解到游戏目录旁
4. 定位游戏目录（识别标志文件），导出游戏目录给引擎
5. 私有库 `LD_LIBRARY_PATH`、临时配置、日志、退出码守护
6. 退出后由货架返回；崩溃才写状态提示

### 2.5 安装/卸载的安全约定

- 安装前把 `systems.conf` 原样备份一次（`.before-<app>`）
- 系统段整体替换合并，段外内容逐字节保留（Python 脚本，不用 awk 拼接）
- 卸载只移除本应用注册的内容；**游戏、缓存、存档一律保留**
- 主题图标映射：有 json 的自定义主题直接写 `icons.<id>`；内置 dark/light 无可视化 json 时
  生成用户主题并记住原主题，卸载还原

## 3. PocketRM v0.2 目标形态

### 3.1 安装后的设备布局

```
/data/store/apps/pocketrm/                  应用本体（解压包 apps/pocketrm/）
├── VERSION
├── launch.sh                               商店磁贴入口：幂等确保注册 → 打开（v0.2 为货架提示）
├── launch-game.sh                          货架入口：%ROM% → 启动单游戏（主链路）
├── install.sh                              幂等注册：系统段、主题图标、目录、RTP
├── uninstall.sh                            完整卸载（保留游戏/存档）
├── bin/
│   ├── merge-systems.py                     [rpgss] 段安全合并 / 移除
│   ├── auto-cover.py                        缺封面游戏从包内标题画面生成 media/box/<stem>.png
│   ├── shelf-icon.py                        主题图标映射安装 / 还原
│   └── unpack-game.py                       zip 嵌套目录定位与平铺解包
├── runtime/
│   ├── mkxp-z                              aarch64 引擎二进制（复用 v0.1.1 构建产物）
│   └── lib/                                11 个私有 .so（physfs/ogg/vorbis/freetype/...）
├── patches/                                 全局 Ruby 补丁（可选，沿用 v0.1.1）
├── assets/icon.png
└── README.txt · LICENSE-PocketRM.md

/data/store/tiles/PocketRM.sh                商店磁贴包装脚本
/data/store/tiles/media/box/PocketRM.png
/data/store/tiles/media/label/PocketRM.png

roms/rpgss/                                 游戏目录（卡2 /run/sd2/roms/rpgss，内置 /data/roms/rpgss）
├── <游戏文件夹>/                            含 Game.ini / Game.rgss3a / Game.rgssad
├── <游戏>.zip                              打包游戏（python zipfile 解包到可写缓存）
├── media/box/<游戏名>.png                   货架封面（auto-cover 从标题画面生成）
├── .pocketrm-cache/<md5>/                  zip 解包缓存（可写，存档落点）
└── _rtp/{XP,VX,VXAce}/                      RTP 素材
```

### 3.2 注册的系统段（`[rpgss]`）

```ini
[rpgss]
name = RPG Maker XP / VX / VX Ace
maker = PocketRM
folder = rpgss
ext = zip rgssad rgss2a rgss3a
run = /data/store/apps/pocketrm/launch-game.sh %ROM%
perf = balanced
always = yes
display = handheld
changed = /data/store/apps/pocketrm/bin/auto-cover.py
covers = own
```

说明：
- `ext` 只匹配 loose 文件；游戏文件夹由货架按识别标志列出（与 EasyRPG 文件夹游戏一致）
- `perf = balanced`：mkxp-z 解释器比 EasyRPG 重，不用 powersave 锁频；真机掉帧再调
- `changed` 指向 auto-cover.py：进菜单、拷完游戏后后台补封面
- 不写 `core.rpgss`：mkxp-z 是独立引擎，不是 RetroArch 核心（`core.*` 仅用于 RetroArch 回退）

### 3.3 游戏发现与识别标志

| RGSS 版本 | 标志 |
|---|---|
| XP（RGSS1） | `Game.rgssad`，或 `Game.ini` 中 `Library=RGSS100j` |
| VX（RGSS2） | `Game.ini` 中 `Library=RGSS200j` |
| VX Ace（RGSS3） | `Game.rgss3a`，或 `Game.ini` 中 `Library=RGSS300.dll` |

- 归档识别：`.zip`（python zipfile）；7z 掌机无解压工具，v0.2 不支持
- 解包缓存：`/data/roms/rpgss/.pocketrm-cache/<全路径 md5 前 12 位>/`，源文件 mtime+size 变化才重建
- 存档落点：跟随游戏所在卡——sd2 → `/run/sd2/roms/savestates/rpgss/<ID>/`，否则 `/data/roms/savestates/rpgss/<ID>/`

### 3.4 launch-game.sh 链路（复用 v0.1.1 已验证的运行逻辑）

1. `GAME=$1`（货架传入，带引号，可能是文件夹或 zip）
2. 后台触发 auto-cover（锁目录 + timeout 90s + 丢弃输出）
3. zip → 解包缓存；定位游戏目录（含上述标志之一的最浅目录）
4. 识别 RGSS 版本；RTP 路径按两卡顺序查找
5. 在存档目录下生成 `mkxp.json`（gameFolder / rgssVersion / RTP / patches / 字体替代…）；
   游戏自带 `mkxp.json` 作为基底合并
6. `LD_LIBRARY_PATH=$APP/runtime/lib`；SDL/ALSA 环境变量；`XDG_DATA_HOME=$SAVE/data`
7. `cd` 运行目录后执行 `runtime/mkxp-z`，日志写到存档目录 `logs/session.log`

### 3.5 install.sh / uninstall.sh 行为

**install.sh（幂等）**
- 确保应用目录内运行时、库、脚本就位（安装包解压即就位，脚本只做注册）
- 首次运行备份 `systems.conf` → `systems.conf.before-pocketrm`
- `merge-systems.py` 替换/插入 `[rpgss]` 段，段外逐字节保留
- `shelf-icon.py install` 注册系统图标到当前主题
- 两卡创建 `roms/rpgss/_rtp/{XP,VX,VXAce}` 与说明 README
- 调 `systems-merge` 刷新合并列表；`sync`

**uninstall.sh**
- `merge-systems.py remove` 移除 `[rpgss]` 段
- `shelf-icon.py uninstall` 还原主题
- 删除应用目录、磁贴脚本与磁贴封面
- 保留 `roms/rpgss/` 游戏、封面、缓存与 `savestates/rpgss/` 存档
- 再次 `systems-merge`

### 3.6 与 v0.1.1 Ports 布局的关系

- v0.2 打包层放在 `packaging/`（store 形态）；旧 `porting/` Ports 文件保留为历史参考，不再随包发布
- v0.1.1 已装机的 Ports 条目（`roms/ports/PocketRM.sh`、gamelist.xml 条目）在 v0.2 安装时由
  `install.sh` 检测并清理遗留快捷方式；卸载脚本同样清理
- 引擎二进制与私有库不变，直接从 v0.1.1 构建产物迁入 staging；引擎源码改动另走交叉编译

## 4. 验证状态

已在掌机实测通过（2026-12-25）：

- `install.sh` 注册 `[rpgss]`、写入 `ocean` 主题 `icons.rpgss`、清理旧 Ports 快捷方式、建两卡 RTP 目录
- `auto-cover.py` 生成 `roms/rpgss/media/box/Asanuma.png`（v0.2.7 起从 `Game.rgss3a` 内 `Graphics/Titles1/title.jpg` 解出缩放，320×448 标题封面）
- `launch-game.sh`（桩 runtime）两条链路：文件夹游戏（RGSS3、存档 `savestates/rpgss/Asanuma/`、
  合并游戏自带 `mkxp.json`）与 zip 游戏（嵌套目录平铺解包到 `.pocketrm-cache/<md5 12位>/`）

仍需真机人工确认（必须从菜单进入，不 SSH 直启）：

1. 货架是否列出游戏文件夹（EasyRPG 同为文件夹游戏，预期一致；若只列 loose 文件，需补 `changed` 生成清单）
2. 系统段注册后图标/名称在当前主题（`user:ocean`）下的显示
3. 选中货架条目 → launch-game.sh → mkxp-z 拿 DRM master 走到图形窗口

## 5. 暂不纳入 v0.2（路线图）

- 应用内双屏选择器（参考 easyrpg-picker.py，Python + ctypes SDL2 网格 UI）——货架已是主入口，选择器列为 v0.3
- 游戏内设置面板、中文语言选择、长按 Select 重启等
- 7z / squashfs 归档支持
