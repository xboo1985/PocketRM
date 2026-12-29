# PocketRM 前置补丁：修复 TRGSSX.dll 等 Windows 专用文字扩展被替换后的文字不显示。
#
# 背景：部分 RGSS3 游戏（如《永冻之壳 The Shell of Permafrost》）带
# KGC::BitmapExtension（DEFAULT_MODE = 1），在脚本里执行：
#   alias _draw_text draw_text
#   alias _text_size text_size
#   alias draw_text draw_text_na     # draw_text_na -> TRGSSX.dll!DrawTextNAA
#   alias text_size text_size_na     # text_size_na -> TRGSSX.dll!GetTextSizeNAA
# TRGSSX.dll 是 Windows 原生 DLL，mkxp-z（Linux/ARM）加载不到；000-win32-stub.rb 把
# Win32API 加载失败变成了"返回 0 的空操作"，使游戏原有的 rescue（设置 NO_TRGSSX 并退出）
# 不会触发，于是 draw_text 静默什么都不画、text_size 返回 0x0 矩形（字宽为 0），表现为
# "对话框边框和立绘都在，里面一个字也没有"。
#
# 做法：等游戏脚本加载完（Bitmap 上出现 _draw_text / _text_size）后，在首次 Input.update
# 时把 draw_text / text_size 别名还原回原生实现，字体继续走 launch-game.sh 的 fontSub
# （simsun -> fusion pixel 12px prop zh-hans），不影响没有 _draw_text 的游戏。

begin
  module PocketRMTrgssxText
    module_function

    def restore_bitmap_text
      return false unless defined?(Bitmap)
      return false unless Bitmap.method_defined?(:_draw_text)
      return false unless Bitmap.method_defined?(:_text_size)
      changed = false
      if Bitmap.instance_method(:draw_text) != Bitmap.instance_method(:_draw_text)
        Bitmap.send(:alias_method, :draw_text, :_draw_text)
        changed = true
      end
      if Bitmap.instance_method(:text_size) != Bitmap.instance_method(:_text_size)
        Bitmap.send(:alias_method, :text_size, :_text_size)
        changed = true
      end
      if changed
        $stderr.puts("[PocketRM] TRGSSX text disabled: restored Bitmap#draw_text/#text_size to native")
      end
      true
    rescue Exception => e
      $stderr.puts("[PocketRM] trgssx-text restore error: #{e.class}: #{e}")
      true
    end
  end

  # singleton_class.prepend 优先于游戏脚本之后对 Input.update 的重定义/alias，不会形成递归
  module PocketRMTrgssxTextHook
    def update(*args)
      r = super(*args)
      begin
        unless @pocketrm_trgssx_text_done
          @pocketrm_trgssx_text_done = PocketRMTrgssxText.restore_bitmap_text
        end
      rescue Exception
      end
      r
    end
  end
  Input.singleton_class.prepend(PocketRMTrgssxTextHook)
rescue Exception => e
  $stderr.puts("[PocketRM] 007-trgssx-text load error: #{e}")
end
