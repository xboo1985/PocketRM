## PocketRM v0.3.1 — 双屏启动器正式版（中英双语 / 首次选语言 / R2 快进 / 音量 OSD）

适用设备：**Anbernic RG DS / RG DS Plus（BananaOS 0.8.1，aarch64）**。引擎基于 mkxp-z 2.4.2（GLES 后端、内置 Ruby 3.1.3、ALSA 音频）。本包安装到 `/data/store`，在主菜单原生「RPG Maker」货架列出游戏，商店磁贴打开双屏游戏墙启动器。

### 安装与升级

1. 下载 `PocketRM-v0.3.1-BananaOS-aarch64.zip`（约 11.4 MiB）。
2. 直接解压到卡 1 的 **`/data/store`** 目录（ZIP 顶层就是 `apps/`、`tiles/`，不要多套一层目录）。
3. 手动解压后建议执行一次 `sh /data/store/install.sh` 补齐可执行权限并注册；以后直接点商店里的 **PocketRM** 磁贴进入双屏启动器，或点系统货架上的游戏图标直接开玩。
- 已在运行旧版的掌机：本包为幂等覆盖安装，游戏、存档、封面均保留。若覆盖前曾手动测试过旧文件，解压覆盖后运行一次 `sh /data/store/apps/pocketrm/install.sh` 即可。

### 启动器新功能（v0.3.1 重点）

- **首次选语言 + 中英双语**：参考 EasyRPG，首次打开启动器弹出双屏「中文 / English」选择页，选完自动记住不再弹；以后随时可在 **设置第 1 行「语言 / Language」**按 A 或左右方向键切换，全界面与提示立即切换。
- **封面四级兜底 + 游戏内标题抓图**：自动从标题图生成封面；对于脚本动态画标题、静态解包拿不到标题图的游戏（如 BLACK SOULS），首次运行自动截下标题画面并在退出后合成标准封面。已有封面不被覆盖。
- **引擎精确识别 + 内置简介库**：`engine_probe.py` 精确识别 RGSS1 / RGSS2 / RGSS3；内置精选中文简介（`gameinfo.json`）与 **1828 款**索引简介库（`rmdb.json`），下屏显示简介并标注来源，也支持自己在 `gameinfo.json` 的 `games` 段添加/覆盖简介。
- **更好用的列表操作**：L / R **首尾循环翻页**（第一页与最后一页相连）、X 循环筛选（全部 / 卡 1 / 卡 2）、Y 进设置、A 启动、下屏触摸支持；B 双击或 START 退出；F 键在启动器内不再误退出。

### 游戏内新功能与修复

- **按住 R2 4 倍快进**：按住 R2 即 4x 加速，右上角显示 `▶▶ 4x` 角标，松开恢复 1x，BGM 音高不变；L2 完全不占用。
- **游戏内音量 OSD**：按物理音量键时在游戏画面上显示 BananaOS 系统音量条，2.5 秒自动消失。
- **按键与强退修正**：单按 **F** 或 **L2** 不再强制退出游戏；**F + Start** 同时按住才退出且不弹「崩溃」假提示；修复多手柄节点漏听（`event10` 字典序误选）。
- **游戏兼容与稳定性**：修复部分 Black Souls 改版与 **Fanastasis** 启动失败/闪退（扩充 Win32API 桩、纯 Ruby 实现 INI 读写使默认音量正确返回、修正 `mkxp.json` 路径合并）；修复 King Exit 无声根因（INI 音量读取桩不再返回 0）并加入场景 Viewport 自动释放补丁（`002`）；修复默认缩放未走最近邻、无配置时未默认备份存档、空壳 RTP 目录干扰启动、中文标点方块与字体缺失问题。
- **双卡支持**：游戏放卡 1 或卡 2 的 `roms/rpgss/` 均可识别，RTP 同理两卡搜索。

### RTP 资源包（不在主包内，请自行下载解压）

RTP 三套共约 250 MB，**不打进应用安装包**。请从以下链接下载后解压到任意一张卡的 `roms/rpgss/_rtp/{XP,VX,VXAce}/`（文件夹名保持 `XP` / `VX` / `VXAce`）：

- [PocketRM-RTP-XP.zip](https://github.com/xboo1985/PocketRM/releases/download/v0.2.11/PocketRM-RTP-XP.zip)（解压约 20.3 MB）
- [PocketRM-RTP-VX.zip](https://github.com/xboo1985/PocketRM/releases/download/v0.2.11/PocketRM-RTP-VX.zip)（解压约 39.0 MB）
- [PocketRM-RTP-VXAce.zip](https://github.com/xboo1985/PocketRM/releases/download/v0.2.11/PocketRM-RTP-VXAce.zip)（解压约 193.2 MB）

> 这三个 RTP 包与 v0.2.11 完全相同，直接复用官方已上传的附件链接。也可以把 `PocketRM-RTP-*.zip` 原样放到 `roms/rpgss/` 下，首次启动游戏时自动解压到 `_rtp/`。只解压了空目录骨架的 RTP 会被自动跳过。

### 按键速查

- **启动器**：十字键移动；**L / R** 循环翻页；**A** 启动/确认；**X** 筛选卡位；**Y** 设置；**B** 设置内返回/列表内 0.6 秒连按两次退出；**START** 退出；下屏支持触摸。
- **游戏内**：A 确定、B 取消/菜单、Y 冲刺、X 附加键、L/R 换页；**R2 按住 4x 快进**；**音量键显示音量 OSD**；**F + Start** 强制退出。

### 启动器实渲染预览（QEMU 测试环境）

| 首次选语言（上屏） | English 选中（上屏） |
|---|---|
| ![](https://raw.githubusercontent.com/xboo1985/PocketRM/v0.3.1/docs/screenshots/lang-pick-zh-top.png) | ![](https://raw.githubusercontent.com/xboo1985/PocketRM/v0.3.1/docs/screenshots/lang-pick-en-top.png) |

| 中文游戏封面墙（上屏） | 英文设置页第 1 行 Language（下屏） |
|---|---|
| ![](https://raw.githubusercontent.com/xboo1985/PocketRM/v0.3.1/docs/screenshots/grid-zh-top.png) | ![](https://raw.githubusercontent.com/xboo1985/PocketRM/v0.3.1/docs/screenshots/settings-en-bottom.png) |

### 许可

- 引擎 mkxp-z：GPLv2+；适配层（`packaging/`、`build/`、`patches/`）：MIT；其余随包组件见 `THIRD_PARTY_NOTICES.md`。
- 本发布不含任何商业游戏本体、存档或个人日志，请自备正版游戏。
