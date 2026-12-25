# PocketRM 前置补丁：把"找不到的 Windows DLL 调用"变成无害的空操作。
#
# 为什么需要：RPG Maker 时代的日系游戏普遍用
#   Win32API.new('kernel32', 'GetVolumeInformationA', ...)
# 去做音量控制、假全屏、窗口置顶这类**可选**功能。mkxp-z 的 Win32API（MiniFFI）
# 在找不到对应 .so 时会在 initialize 里直接抛 RuntimeError，而这个调用发生在脚本
# 体的顶层（脚本加载阶段），于是游戏还没进标题就退出。
#   King Exit   → 155:音量調整      Failed loading kernel32
#   Fanastasis  → 199:【差替】エセフルスクリーン  Failed loading user32
#
# 做法：给 initialize 包一层 rescue，加载失败就记成"哑对象"，call 一律返回 0。
# 真能加载的 DLL 仍然走 mkxp-z 原实现，行为完全不变。
#
# 这个文件通过 mkxp.json 的 preloadScript 在游戏脚本之前执行，不要改名。

if defined?(Win32API)
  class Win32API
    unless method_defined?(:pocketrm_initialize_orig)
      alias_method :pocketrm_initialize_orig, :initialize
      alias_method :pocketrm_call_orig, :call
    end

    def initialize(dll, func, *args)
      @pocketrm_stubbed = false
      begin
        pocketrm_initialize_orig(dll, func, *args)
      rescue Exception
        @pocketrm_stubbed = true
        @pocketrm_dll = dll
        @pocketrm_func = func
        begin
          $stderr.puts("PocketRM: Win32API #{dll}!#{func} 不可用，已按空操作处理")
        rescue Exception
        end
        nil
      end
    end

    def call(*args)
      return 0 if @pocketrm_stubbed
      pocketrm_call_orig(*args)
    end
    alias_method :Call, :call
  end
end
