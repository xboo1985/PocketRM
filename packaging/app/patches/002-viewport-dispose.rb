# PocketRM 前置补丁：Viewport dispose 时同步释放仍挂在其上的孤儿 Sprite
#
# 背景（King Exit 等游戏真机闪退根因）：
#   部分游戏会把特效 Sprite 放进全局数组（如 $game_temp.r_effect_sprites），
#   新游戏重建 $game_temp 时旧数组被直接丢弃，旧场景释放 @viewport3 后，
#   这些 Sprite 自身未 dispose，却引用着一个已 dispose 的 Viewport。
#   mkxp-z 每次合成画面（Graphics.transition / Graphics.update）都会触发
#   shState->prepareDraw 遍历所有未释放 Sprite，在 sprite.cpp 里调用
#   viewport->getVisible()；mkxp-z 对已 dispose 的 Viewport 调 getVisible
#   会抛 RGSSError("disposed viewport")，导致游戏异常退出（且 rc=0 假正常退出）。
#
# 修复策略：
#   钩住 Viewport#dispose，在真正释放 Viewport 之前，把仍指向它的未释放
#   Sprite 一并 dispose。原始 RGSS3 里这些孤儿 Sprite 也不会再显示出来，
#   所以释放它们与原版行为一致，且能彻底消除 prepareDraw 阶段的崩溃。
#
# 本文件通过 mkxp.json 的 preloadScript 在游戏脚本之前执行，不要改名。

# 让诊断输出实时写入日志（默认重定向到文件时按块缓冲，崩溃/强杀前容易丢日志）
begin
  $stdout.sync = true
rescue Exception
end

class Viewport
  unless method_defined?(:pocketrm_orig_dispose)
    alias_method :pocketrm_orig_dispose, :dispose

    def dispose
      begin
        cleaned = 0
        ObjectSpace.each_object(Sprite) do |s|
          begin
            next if s.disposed?
            vp = s.viewport
            if vp.equal?(self)
              s.dispose
              cleaned += 1
            end
          rescue Exception
            # 单个 sprite 检查失败不影响其余清理，也不影响 viewport 本身释放
          end
        end
        if cleaned > 0
          begin
            puts("PocketRM: Viewport#dispose 已清理 #{cleaned} 个仍挂载其上的残留 Sprite")
          rescue Exception
          end
        end
      rescue Exception
      end

      pocketrm_orig_dispose
    end
  end
end
