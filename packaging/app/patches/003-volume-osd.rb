# PocketRM 前置补丁：游戏内音量 OSD（屏幕音量浮层）。
#
# BananaOS 的物理音量键由常驻守护 bananad 统一处理：调系统音量并把结果写入
# /run/banana/osd（内容形如 "volume 35"）。banana-ui（主菜单）和 bananafront（移植前端）
# 都通过监听这个文件来显示系统音量条；游戏运行期间 banana-ui 让出了 DRM 画面，不再显示。
# 本补丁沿用同一机制：在游戏内监听 /run/banana/osd，一旦音量数值发生变化，就在游戏画面
# 顶层叠一个原生蓝色喇叭风格的音量条（z = 100000 的独立 Viewport，不归属任何场景，跨场景
# 不消失），2.5 秒后自动隐藏。不拦截按键、不修改音量，音量仍由 bananad 控制。
#
# 环境变量：
#   POCKETRM_VOLUME_OSD=0   关闭游戏内音量浮层（默认开启）
#   POCKETRM_OSD_FILE       指定 osd 状态文件（默认 /run/banana/osd，主要用于测试）

begin
  $stdout.sync = true if $stdout.respond_to?(:sync=)

  module PocketRMVolumeOSD
    OSD_FILE = ENV["POCKETRM_OSD_FILE"] || "/run/banana/osd"
    SHOW_SECONDS = 2.5
    POLL_INTERVAL = 0.1

    FONT5X7 = {
      "0" => [14, 17, 19, 21, 25, 17, 14],
      "1" => [4, 12, 4, 4, 4, 4, 14],
      "2" => [14, 17, 1, 2, 4, 8, 31],
      "3" => [31, 2, 4, 2, 1, 17, 14],
      "4" => [2, 6, 10, 18, 31, 2, 2],
      "5" => [31, 16, 30, 1, 1, 17, 14],
      "6" => [6, 8, 16, 30, 17, 17, 14],
      "7" => [31, 1, 2, 4, 8, 8, 8],
      "8" => [14, 17, 17, 14, 17, 17, 14],
      "9" => [14, 17, 17, 15, 1, 2, 12],
      "%" => [24, 25, 2, 4, 8, 19, 3]
    }.freeze

    @enabled = (ENV["POCKETRM_VOLUME_OSD"] != "0") && Dir.exist?("/run/banana")
    @last_content = nil
    @last_poll = 0.0
    @hide_at = 0.0
    @vp = nil
    @sprite = nil
    @bmp = nil
    @vp_w = 0
    @vp_h = 0
    @shown_once = false

    module_function

    def mono
      Process.clock_gettime(Process::CLOCK_MONOTONIC)
    rescue Exception
      Time.now.to_f
    end

    def read_level
      return :unchanged unless File.file?(OSD_FILE)
      txt = File.read(OSD_FILE)
      if @last_content.nil?
        # 启动时已有内容不算变化，避免一进游戏就弹一次旧音量
        @last_content = txt
        return :unchanged
      end
      return :unchanged if txt == @last_content
      @last_content = txt
      if txt =~ /\Avolume\s+(\d+)/
        v = $1.to_i
        v = 0 if v < 0
        v = 100 if v > 100
        return v
      end
      :unchanged
    rescue Exception
      :unchanged
    end

    def log_once(key, msg)
      @err_seen ||= {}
      return if @err_seen[key]
      @err_seen[key] = true
      begin
        $stderr.puts("PocketRM: 音量 OSD #{msg}")
      rescue Exception
      end
    end

    def tick
      return unless @enabled
      now = mono
      # 合并一帧内多次 Input.update 调用，同时负责到时隐藏
      if now - @last_poll >= 0.03
        @last_poll = now
        begin
          if @vp && !@vp.disposed? && !@sprite.nil? && @sprite.visible
            @sprite.visible = false if now >= @hide_at
          end
        rescue Exception
          @vp = nil
          @sprite = nil
          @bmp = nil
        end
      end
      return if now - (@last_level_poll || 0.0) < POLL_INTERVAL && !@last_content.nil?
      @last_level_poll = now

      lv = read_level
      return if lv == :unchanged
      show(lv)
    end

    def ensure_overlay
      w = Graphics.width
      h = Graphics.height
      if @vp.nil? || @vp.disposed? || @vp_w != w || @vp_h != h
        dispose_overlay
        vp = Viewport.new(0, 0, w, h)
        vp.z = 100000
        @vp = vp
        sp = Sprite.new(vp)
        sp.z = 100000
        sp.visible = false
        @sprite = sp
        @vp_w = w
        @vp_h = h
      end
      @sprite
    rescue Exception
      nil
    end

    def dispose_overlay
      [@bmp, @sprite].compact.each do |o|
        o.dispose unless o.disposed?
      rescue Exception
      end
      if @vp
        @vp.dispose unless @vp.disposed?
      end
    rescue Exception
    ensure
      @vp = nil
      @sprite = nil
      @bmp = nil
    end

    def fill_rrect(bmp, x, y, w, h, r, color)
      w = w.to_i
      h = h.to_i
      r = r.to_i
      return if w <= 0 || h <= 0
      r = 0 if r < 0
      maxr = [w, h].min / 2
      r = maxr if r > maxr
      if r == 0
        bmp.fill_rect(x, y, w, h, color)
        return
      end
      r2 = (r * r).to_f
      h.times do |dy|
        inset = 0
        if dy < r
          dy0 = r - dy
          inset = (r - Math.sqrt(r2 - dy0 * dy0)).ceil
        elsif dy >= h - r
          dy0 = dy - (h - r) + 1
          inset = (r - Math.sqrt(r2 - dy0 * dy0)).ceil
        end
        inset = 0 if inset < 0
        bmp.fill_rect(x + inset, y + dy, w - 2 * inset, 1, color)
      end
    end

    def draw_speaker(bmp, x, y, s, color)
      # 喇叭后盒
      bx1 = x + (s * 0.06).round
      bx2 = x + (s * 0.30).round
      by1 = y + (s * 0.28).round
      by2 = y + (s * 0.72).round
      bmp.fill_rect(bx1, by1, [bx2 - bx1, 1].max, [by2 - by1, 1].max, color)
      # 喇叭锥体（逐行梯形）
      cx1 = (s * 0.26).round
      cx2 = (s * 0.58).round
      cx2.times do |dx|
        tt = dx <= cx1 ? (dx.to_f / [cx1, 1].max) * 0.3 : 0.3 + (dx - cx1).to_f / [(cx2 - cx1), 1].max * 0.7
        half = (s * (0.14 + 0.28 * tt)).round
        cy = y + (s * 0.5).round
        bmp.fill_rect(x + dx, cy - half, 1, half * 2, color)
      end
    end

    def draw_waves_or_mute(bmp, x, y, s, level)
      cx = x + (s * 0.56)
      cy = y + (s * 0.5)
      white = Color.new(225, 238, 255, 255)
      if level == 0
        red = Color.new(255, 110, 100, 255)
        # 红色叉号表示静音
        2.times do |pass|
          0.upto(18) do |i|
            px = (cx + 2 + i).round
            py1 = (cy - 9 + i).round
            py2 = (cy + 9 - i).round
            bmp.fill_rect(px - pass, py1 - 1, 2, 3, red)
            bmp.fill_rect(px - pass, py2 - 1, 2, 3, red)
          end
        end
      else
        n_arcs = level > 66 ? 3 : (level > 30 ? 2 : 1)
        [0.66, 0.84, 1.02].first(n_arcs).each do |r|
          rr = s * r
          steps = 18
          0.upto(steps) do |i|
            ang = (-50.0 + 100.0 * i / steps) * Math::PI / 180.0
            px = (cx + rr * Math.cos(ang)).round
            py = (cy + rr * Math.sin(ang)).round
            bmp.fill_rect(px - 1, py - 1, 3, 3, white)
          end
        end
      end
    end

    def draw_label(bmp, text, x_right, y_center, sc, color)
      glyph_w = 5 * sc
      adv = 6 * sc
      total = text.length * adv - sc
      x0 = x_right - total
      y0 = (y_center - (7 * sc) / 2.0).round
      text.each_char.with_index do |ch, idx|
        rows = FONT5X7[ch]
        next unless rows
        gx = x0 + idx * adv
        rows.each_with_index do |bits, ry|
          c = 0
          while c < 5
            if (bits & (1 << (4 - c))) != 0
              c1 = c
              c += 1
              c += 1 while c < 5 && (bits & (1 << (4 - c))) != 0
              bmp.fill_rect(gx + c1 * sc, y0 + ry * sc, (c - c1) * sc, sc, color)
            else
              c += 1
            end
          end
        end
      end
    end

    def show(level)
      sp = ensure_overlay
      return unless sp
      gw = Graphics.width
      gh = Graphics.height

      w = [[(gw * 0.48).to_i, 220].max, 320].min
      h = (w * 0.20).to_i
      bmp = Bitmap.new(w, h)
      bmp.clear

      # 深色半透明圆角底板
      fill_rrect(bmp, 0, 0, w, h, h / 3, Color.new(14, 20, 30, 220))

      p = (h * 0.24).round
      s = h - 2 * p

      draw_speaker(bmp, p, p, s, Color.new(96, 178, 255, 255))
      draw_waves_or_mute(bmp, p, p, s, level)

      label = "#{level}%"
      sc = h >= 52 ? 3 : 2
      adv = 6 * sc
      text_w = label.length * adv - sc
      text_x_right = w - p

      bx = p + s + 10
      bw = text_x_right - text_w - 12 - bx
      bw = 40 if bw < 40
      bh = [(h * 0.22).round, 8].max
      by = (h - bh) / 2

      fill_rrect(bmp, bx, by, bw, bh, bh / 2, Color.new(64, 76, 94, 235))
      fw = (bw * level / 100.0).round
      fw = 2 if fw > 0 && fw < 2
      fill_rrect(bmp, bx, by, fw, bh, bh / 2, Color.new(96, 178, 255, 255)) if fw > 0

      draw_label(bmp, label, text_x_right, h / 2.0, sc, Color.new(240, 246, 255, 255))

      old_bmp = sp.bitmap
      sp.bitmap = bmp
      @bmp = bmp
      begin
        old_bmp.dispose if old_bmp && !old_bmp.disposed?
      rescue Exception
      end
      sp.x = (gw - w) / 2
      sp.y = [12, (gh * 0.03).to_i].max
      sp.visible = true
      @hide_at = mono + SHOW_SECONDS
      $stderr.puts("PocketRM: 音量 OSD 显示 #{level}%")
    rescue Exception => e
      log_once(e.class.to_s + e.message.to_s, "绘制异常: #{e.class}: #{e.message}")
    end
  end

  # 用 alias + 单例类 def 包装链替代 prepend：游戏若在 class << Input 中用 alias 包装 update
  # （如 Fanastasis 的高速 input.repeat），prepend 会让游戏的 alias 抓到我们的模块，
  # 而 super 又回到游戏的 def update 形成无限递归（SystemStackError）。alias 链单向朝原生收敛。
  class << Input
    unless method_defined?(:pocketrm_volosd_orig_update)
      alias pocketrm_volosd_orig_update update
    end
    def update
      r = pocketrm_volosd_orig_update
      begin
        PocketRMVolumeOSD.tick
      rescue Exception
      end
      r
    end
  end
rescue Exception
end
