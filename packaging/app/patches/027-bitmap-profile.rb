# encoding: utf-8
# PocketRM P1 内存画像：大尺寸 Bitmap.new 分配栈统计（可选，默认关闭）
#
# 用途：
#   022 只修掉了 295:小地图★改~~~~~ 的 3200x3200 临时位图，477 脚本仍有
#   854 处 Bitmap.new（其中 139 处为动态/大尺寸候选）。开启
#   POCKETRM_MEM_PROFILE=1 后，本补丁记录面积超过 640x480 或单边 > 1024
#   的位图分配，输出 CSV 供按 022 模式逐一优化。
#
# 输出：
#   $POCKETRM_BITMAP_PROFILE（默认 $POCKETRM_SAVE_DIR/logs/bitmap-profile.csv）
#   列：ts,w,h,area,script,line
#   at_exit 时打印面积 Top 10 到 session.log。
#
# 开销：
#   仅在 POCKETRM_MEM_PROFILE=1 时 prepend Bitmap#initialize；默认零开销。

if ENV["POCKETRM_MEM_PROFILE"].to_s == "1" && defined?(Bitmap)
  module PocketRMProfileBitmap
    THRESHOLD_AREA = 640 * 480
    THRESHOLD_SIDE = 1024
    MAX_ROWS = 400

    def initialize(*args)
      if args.length >= 2
        w = args[0].to_i
        h = args[1].to_i
        area = w * h
        if area > THRESHOLD_AREA || w > THRESHOLD_SIDE || h > THRESHOLD_SIDE
          PocketRMProfileBitmap.record(w, h, area)
        end
      end
      super
    end

    module_function

    def out_path
      p = ENV["POCKETRM_BITMAP_PROFILE"].to_s
      return p unless p.empty?
      save = ENV["POCKETRM_SAVE_DIR"].to_s
      return File.join(save, "logs", "bitmap-profile.csv") unless save.empty?
      nil
    end

    def caller_script
      caller.each do |frame|
        # mkxp-z evalHelper 的脚本路径形如 "272:  人物跟随:370"，
        # 某些构建会带目录前缀，因此允许行首或 '/' 后开始匹配。
        if frame =~ /(?:^|\/)(\d+):\s*([^:\/]+?):(\d+)\s*(?::in |$)/
          return [$1.to_s, $2.to_s.strip, $3.to_s]
        elsif frame =~ /(?:^|\/)(\d+):\s*([^:\/]+?)\s*(?::in |$)/
          return [$1.to_s, $2.to_s.strip, "0"]
        end
      end
      ["?", "?", "0"]
    end

    def record(w, h, area)
      @rows ||= []
      return if @rows.length >= MAX_ROWS
      sid, title, line = caller_script
      @rows << [area, w, h, sid, title, line]
      fp = out_path
      return unless fp
      begin
        dir = File.dirname(fp)
        Dir.mkdir(dir) unless File.directory?(dir)
        unless @header_written
          File.open(fp, "wb") { |f| f.write("ts,w,h,area,script,line\n") }
          @header_written = true
        end
        File.open(fp, "ab") do |f|
          f.write("%s,%d,%d,%d,%s:%s,%s\n" % [
            Time.now.to_i, w, h, area, sid, title, line
          ])
        end
      rescue Exception
      end
    end

    def dump_summary
      rows = @rows
      return unless rows && !rows.empty?
      top = rows.sort { |a, b| b[0] <=> a[0] }[0, 10]
      $stderr.puts("[PocketRM] Bitmap profile: #{rows.length} large allocation(s), top 10 by area:")
      top.each do |area, w, h, sid, title, line|
        $stderr.puts("  %dx%d = %d px  [%s: %s:%s]" % [w, h, area, sid, title, line])
      end
      $stderr.flush
    rescue Exception
    end
  end

  Bitmap.prepend(PocketRMProfileBitmap)
  at_exit { PocketRMProfileBitmap.dump_summary }
  begin
    $stderr.puts("[PocketRM] Bitmap memory profile enabled (threshold > 640x480)")
    $stderr.flush
  rescue Exception
  end
end
