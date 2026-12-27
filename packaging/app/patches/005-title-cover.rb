# PocketRM 前置补丁：首次运行时自动抓取游戏真实标题画面作为封面原图（第四级兜底）。
#
# 用途：
#   有些游戏（如 BLACK SOULS）的 $data_system.title1_name 为空，标题画面由脚本动态绘制，
#   静态解包拿不到标题图；另一些游戏缺 Titles 目录。当 launch-game.sh 发现该游戏还
#   没有封面文件（或只有待升级的低置信封面）时，会设置环境变量 POCKETRM_COVER_SNAP
#   指向 $SAVE/logs/title-cover-snap.png，本补丁在标题画面稳定时把原图截图写到该路径。
#   游戏退出后由 launch-game.sh 调 auto-cover.py --compose-snap 合成 320x448 标准封面。
#   已有正式封面的游戏 POCKETRM_COVER_SNAP 为空，本补丁完全不启用、零开销。

begin
  if ENV["POCKETRM_COVER_SNAP"] && !ENV["POCKETRM_COVER_SNAP"].empty?

    module PocketRMTitleCover
      SNAP_DST = ENV["POCKETRM_COVER_SNAP"]
      SNAP_DIR = File.dirname(SNAP_DST)
      CUR_PNG = File.join(SNAP_DIR, ".cover-cur.png")
      REF_PNG = File.join(SNAP_DIR, ".cover-ref.png")
      START_T = Process.clock_gettime(Process::CLOCK_MONOTONIC)

      @done = false
      @last_try = 0.0
      @fixed_taken = false
      @ref_ok = false

      module_function

      def mono
        Process.clock_gettime(Process::CLOCK_MONOTONIC)
      end

      def cleanup_tmp
        [CUR_PNG, REF_PNG].each do |p|
          File.delete(p) if File.file?(p)
        end
      rescue Exception
      end

      def copy_file(src, dst)
        data = File.open(src, "rb", &:read)
        File.open(dst, "wb") { |f| f.write(data) }
      end

      # 用 Bitmap 抽样比较亮度与两帧差异；若 mkxp 挂载层不让读外部路径则返回 nil 走时间兜底
      def frame_stats(cur, ref)
        b1 = Bitmap.new(cur)
        w, h = b1.width, b1.height
        sum = 0.0
        pts = []
        12.times do |jy|
          y = [[(jy * h) / 12, 0].max, h - 1].min
          16.times do |ix|
            x = [[(ix * w) / 16, 0].max, w - 1].min
            c = b1.get_pixel(x, y)
            sum += (c.r + c.g + c.b) / 3.0
            pts << [x, y]
          end
        end
        lum = sum / pts.length
        b1.dispose
        diff = nil
        if ref && File.file?(ref)
          begin
            b2 = Bitmap.new(ref)
            b1 = Bitmap.new(cur)
            dsum = 0.0
            pts.each do |px, py|
              ca = b1.get_pixel(px, py)
              cb = b2.get_pixel(px, py)
              dsum += ((ca.r + ca.g + ca.b) - (cb.r + cb.g + cb.b)).abs / 3.0
            end
            b1.dispose
            b2.dispose
            diff = dsum / pts.length
          rescue Exception
            diff = nil
          end
        end
        return [lum, diff]
      rescue Exception
        begin
          b1.dispose if b1 && !b1.disposed?
        rescue Exception
        end
        nil
      end

      def save_shot(reason, elapsed)
        data = File.open(CUR_PNG, "rb", &:read)
        File.open(SNAP_DST, "wb") { |f| f.write(data) } if data && data.bytesize > 1000
        @done = true
        cleanup_tmp
        $stderr.puts("[PocketRM] title-cover captured (#{reason}) at #{elapsed.round(1)}s")
      end
    end

    # 用 include（只引入私有辅助函数，不含 update）+ alias 包装 update，
    # 避免与游戏在 class << Input 中 alias update 的写法形成递归（同 003/004）。
    class << Input
      include PocketRMTitleCover
      unless method_defined?(:pocketrm_titlecover_orig_update)
        alias pocketrm_titlecover_orig_update update
      end

      def update(*args)
        r = pocketrm_titlecover_orig_update(*args)
        begin
          # self 为 Input 单例，实例变量惰性初始化在 self 上
          unless @tc_inited
            @tc_inited = true
            @done = false
            @last_try = 0.0
            @fixed_taken = false
          end
          unless @done
            now = mono - PocketRMTitleCover::START_T
            if now >= 9.0 && now - @last_try >= 3.5
              @last_try = now
              b_ok = true
              begin
                b_ok = Graphics.brightness.to_i >= 40 if defined?(Graphics.brightness)
              rescue Exception
                b_ok = true
              end
              if b_ok && defined?(SceneManager) && SceneManager.scene
                Graphics.screenshot(PocketRMTitleCover::CUR_PNG)
                st = frame_stats(PocketRMTitleCover::CUR_PNG, PocketRMTitleCover::REF_PNG) if File.file?(PocketRMTitleCover::CUR_PNG)
                if st
                  lum, diff = st
                  # 非黑/非全白闪屏，且与上一轮（3.5 秒前）画面几乎不变 → 标题画面已停住
                  if lum > 20.0 && lum < 243.0 && (now >= 12.5) && (diff.nil? || diff < 4.0)
                    save_shot("stable", now)
                  elsif now >= 35.0 && lum > 20.0 && lum < 245.0
                    # 35 秒后仍未找到静止帧：只要亮度正常就抓一张（保底）
                    save_shot("fallback-lum", now)
                  else
                    copy_file(PocketRMTitleCover::CUR_PNG, PocketRMTitleCover::REF_PNG)
                  end
                elsif !@fixed_taken && now >= 12.5
                  # 纯时间兜底：12.5 秒亮度正常即抓一张并立即锁定（不二次覆盖）
                  copy_file(PocketRMTitleCover::CUR_PNG, PocketRMTitleCover::SNAP_DST)
                  @fixed_taken = true
                  @done = true
                  $stderr.puts("[PocketRM] title-cover time-fallback captured at #{now.round(1)}s")
                  cleanup_tmp
                else
                  cleanup_tmp unless File.file?(PocketRMTitleCover::SNAP_DST)
                end
              end
            end
            # 超过 150 秒仍未触发则自动停手
            @done = true if now > 150.0
          end
        rescue Exception => e
          @done = true
          $stderr.puts("[PocketRM] title-cover error: #{e.class}: #{e}")
        end
        r
      end
    end
  end
rescue Exception => e
  $stderr.puts("[PocketRM] title-cover load error: #{e}")
end
