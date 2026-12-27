把 *.rb 放这里：启动游戏时会被复制到存档目录的 patches/，并写进 mkxp.json 的
preloadScript，在游戏脚本之前执行（用来做引擎级兜底）：

- 000-win32-stub.rb（含窗口矩形/桌面区域 API 非零成功兜底，修 Fanastasis 全屏脚本 nil.width）    把加载不到的 Win32API 库（kernel32 / user32 ...）变成空操作；
                       其中 GetPrivateProfileInt / WritePrivateProfileString 走纯 Ruby
                       INI 读写（键缺失返回传入默认值、写入返回 1，文件存于本游戏存档目录
                       POCKETRM_SAVE_DIR 下），避免音量类设置读到 0 导致整局无声。
- 001-ruby18-attrs.rb  容忍 Ruby 1.8 时代的 attr_accessor :$name 写法（Ruby 3.1 会抛
                       NameError: invalid attribute name），忽略 "$" 开头的属性名。
- 002-viewport-dispose.rb 释放 Viewport 时同步释放仍挂在其上的未释放 Sprite，避免孤儿
                       Sprite 在 mkxp-z prepareDraw 阶段访问已释放 Viewport 抛
                       RGSSError: disposed viewport（如 King Exit 新游戏转场闪退）。
- 003-volume-osd.rb     游戏内音量 OSD：监听系统音量守护写入的 /run/banana/osd，音量变化时
                       在游戏画面顶部弹出蓝色喇叭音量条 2.5 秒（不抢按键、不改音量；可用
                       环境变量 POCKETRM_VOLUME_OSD=0 关闭）。
- 004-r2-fast-forward.rb R2 快进：配合 bin/pocketrm-hotkeys.py（单独按住 R2 时把倍率
                       4 写入状态文件 /tmp/pocketrm-ff，松开 R2 即写回 1），在加速时
                       提高 Graphics.frame_rate 并临时开启 Graphics.frameskip，
                       右上角显示 ▶▶ 4x 角标，松开恢复原速；BGM 音高速度不变。
                       依赖 mkxp.json 的 fixedFramerate=0、vsync=false（launch-game.sh 已配好）。
                       可用环境变量 POCKETRM_FF=0 关闭。
- 005-title-cover.rb   缺封面时的实机标题抓拍兜底（仅当 launch-game.sh 传入非空
                       POCKETRM_COVER_SNAP 时启用）：从启动 9 秒后每 3.5 秒采样，
                       找到亮度正常且画面稳定的标题画面时把原图写到 POCKETRM_COVER_SNAP；
                       游戏退出后由 launch-game.sh 调 auto-cover.py --compose-snap
                       合成标准 320x448 封面。已有封面时该环境变量为空，补丁零开销不启用。

注意 patches/ 同时是 mkxp-z 的虚拟文件系统覆盖层，所以这里的 .rb 会先于游戏目录被
搜索；不要用和游戏文件同名的文件名。