把 *.rb 放这里：启动游戏时会被复制到存档目录的 patches/，并写进 mkxp.json 的
preloadScript，在游戏脚本之前执行（用来做引擎级兜底，比如 000-win32-stub.rb 把
加载不到的 Win32API 库变成返回 0 的空操作）。

注意 patches/ 同时是 mkxp-z 的虚拟文件系统覆盖层，所以这里的 .rb 会先于游戏目录被
搜索；不要用和游戏文件同名的文件名。
