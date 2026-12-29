# PocketRM 前置补丁：Viewport dispose 时安全脱离仍挂在其上的残留 Sprite
#
# 背景（King Exit 等游戏真机闪退根因）：
#   部分游戏会把特效 Sprite 放进全局数组（如 $game_temp.r_effect_sprites），
#   新游戏重建 $game_temp 时旧数组被直接丢弃，旧场景释放 @viewport3 后，
#   这些 Sprite 自身未 dispose，却引用着一个已 dispose 的 Viewport。
#   mkxp-z 每次合成画面（Graphics.transition / Graphics.update）都会触发
#   shState->prepareDraw 遍历所有未释放 Sprite，在 sprite.cpp 里调用
#   viewport->getVisible()；mkxp-z 对已 dispose 的 Viewport 调 getVisible
#   会抛 RGSSError("disposed viewport")，导致游戏异常退出（且 rc=0 假正常退出）。
#   注意 mkxp-z 的 ViewportElement 仅在 RGSS1 下连接 wasDisposed 自动释放挂载元素，
#   RGSS3 没连，所以遗留 Sprite 需要兼容层处理。
#
# 修复策略（v2）：
#   钩住 Viewport#dispose，在真正释放 Viewport 之前，把仍指向它的未释放
#   Sprite 用 `s.viewport = nil` 脱离并隐藏（visible = false），而不是调用
#   s.dispose。原因：同一 Viewport 上可能还有游戏窗口尚未轮到 dispose
#   （如 King Exit 145:XPスタイルリフォーム 在 Scene_Base#dispose_all_windows
#   中先被共享 viewport 触发清理、随后自己的 bitmap_dispose 又设置
#   sprite.visible = false），若提前 dispose 这些 Sprite，游戏后续 dispose 链
#   会抛 RGSSError("disposed sprite") 中途闪退。
#   脱离开销与 dispose 相当，但 Sprite 对象保持有效：既不触发 prepareDraw
#   的 disposed viewport 崩溃，也不会破坏游戏自己的释放流程。
#
# 本文件通过 mkxp.json 的 preloadScript 在游戏脚本之前执行，不要改名。
#
# v3：仅对 RGSS3 生效（由 launch-game.sh 导出 POCKETRM_RGSS_VER）。
# RGSS1 下 mkxp-z 的 ViewportElement 已连接 wasDisposed 自动释放挂载 Sprite，
# 预先把 Sprite 从 Viewport 脱离反而打断 XP 引擎自己的释放链，故 RGSS1 跳过本补丁。

if ENV["POCKETRM_RGSS_VER"].to_s == "3"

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
            next unless vp.equal?(self)
            s.viewport = nil
            s.visible = false
            cleaned += 1
          rescue Exception
            # 单个 sprite 脱离失败不影响其余处理，也不影响 viewport 本身释放
          end
        end
        if cleaned > 0
          begin
            puts("PocketRM: Viewport#dispose 已安全脱离 #{cleaned} 个仍挂载其上的残留 Sprite")
          rescue Exception
          end
        end
      rescue Exception
      end

      pocketrm_orig_dispose
    end
  end
end

end # POCKETRM_RGSS_VER == 3
