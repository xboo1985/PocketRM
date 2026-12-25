把 *.rb 放这里：启动游戏时会被复制到存档目录的 patches/，并写进 mkxp.json 的
preloadScript，在游戏脚本之前执行（用来做引擎级兜底）：

- 000-win32-stub.rb    把加载不到的 Win32API 库（kernel32 / user32 ...）变成返回 0 的空操作；
- 001-ruby18-attrs.rb  容忍 Ruby 1.8 时代的 attr_accessor :$name 写法（Ruby 3.1 会抛
                       NameError: invalid attribute name），忽略 "$" 开头的属性名。

注意 patches/ 同时是 mkxp-z 的虚拟文件系统覆盖层，所以这里的 .rb 会先于游戏目录被
搜索；不要用和游戏文件同名的文件名。