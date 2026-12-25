PocketRM — RPG Maker XP / VX / VX Ace 运行时（mkxp-z，面向 BananaOS / RG DS Plus）

## 这是什么
围绕 mkxp-z 2.4.2 裁剪的 aarch64 运行时，把 RPG Maker XP/VX/VX Ace 游戏直接
接入 BananaOS 原生货架：游戏放在 roms/rpgss/，出现在主菜单「RPG Maker」行，
选中即运行。

## 目录
- launch.sh        商店磁贴入口（补注册、补封面）
- launch-game.sh   货架入口：接收 %ROM% 路径，解包缓存、识别版本、生成 mkxp.json 并启动
- install.sh       幂等注册系统段与主题图标
- uninstall.sh     完整卸载（保留游戏/存档）
- runtime/         mkxp-z 二进制与私有 .so
- bin/             系统段合并、自动封面、主题图标、zip 解包辅助脚本
- patches/         全局 Ruby 补丁（可选）

## 游戏放哪
- 卡2：/run/sd2/roms/rpgss/
- 内置：/data/roms/rpgss/
放游戏文件夹（Game.ini / Game.rgss3a / Game.rgssad）或 .zip 均可。

## RTP 素材（不在安装包内，需要自行下载解压）
官方 RTP 合计约 250 MB，不随本包分发。到 Release 附件下载
PocketRM-RTP-XP.zip / PocketRM-RTP-VX.zip / PocketRM-RTP-VXAce.zip，
解压到任意一张卡的 roms/rpgss/_rtp/ 下（得到 _rtp/XP、_rtp/VX、_rtp/VXAce，
里面再是 Graphics/Audio/Fonts）。也可以把 PocketRM-RTP-*.zip 直接放到
roms/rpgss/ 下，launch-game.sh 首次启动时会自动展开到同卡 _rtp/。
两张卡的 _rtp 都会被加入 mkxp.json 的 RTP 搜索路径（v0.2.11）。

## 卸载
运行：sh /data/store/apps/pocketrm/uninstall.sh
游戏、封面、缓存与存档保留。

> 本包不含任何游戏本体、存档或日志。请自备正版游戏。