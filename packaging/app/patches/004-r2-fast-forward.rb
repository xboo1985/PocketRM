# PocketRM 前置补丁：按住 R2 固定 4x 快进（右上角角标显示 ▶▶ 4x）。
#
# 原理：
#   RGSS 游戏每轮主循环在 Graphics.update 里做一次 C++ 限帧休眠（fpsLimiter），逻辑本身
#   每轮推进一帧（地图移动、事件 wait、文字打字、镜头滚动、淡入淡出等全部按帧推进）。
#   把 Graphics.frame_rate 从基础帧率（通常 60）临时改成 120/180/240，同时打开
#   Graphics.frameskip（GPU 画不及的时候 C++ 自动跳过重绘但逻辑照跑），整个游戏循环
#   就按目标倍率运行；松开按键恢复原 frame_rate 与原 frameskip。
#   前提：mkxp.json 的 fixedFramerate 必须为 0（否则 Graphics::setFrameRate 会提前返回），
#   vsync 必须为 false（避免垂直同步把帧率锁在屏幕 60Hz）。这两项由 launch-game.sh 负责。
#
# 输入来源：
#   bin/pocketrm-hotkeys.py 非独占监听 evdev 手柄，单独按住 R2（BTN_TR2 313）时写 4 到
#   状态文件（默认 /tmp/pocketrm-ff），松开 R2 写回 1。R2 本身不在 mkxp-z 默认 RGSS
#   按键表内，所以不会把多余按键注入游戏；L2 完全不参与。
#   BGM 由 OpenAL 按真实时间播放，快进时音乐音高与速度不变。
#
# 环境变量：
#   POCKETRM_FF=0           关闭快进功能（默认开启）
#   POCKETRM_FF_FILE        倍率状态文件路径（默认 /tmp/pocketrm-ff）

begin
  $stdout.sync = true if $stdout.respond_to?(:sync=)

  module PocketRMFastForward
    FF_FILE = ENV["POCKETRM_FF_FILE"] || "/tmp/pocketrm-ff"
    POLL_INTERVAL = 0.05

    FONT5X7 = {
      "2" => [14, 17, 1, 2, 4, 8, 31],
      "3" => [31, 2, 4, 2, 1, 17, 14],
      "4" => [2, 6, 10, 18, 31, 2, 2],
      "x" => [0, 17, 10, 4, 10, 17, 0]
    }.freeze

    @enabled = ENV["POCKETRM_FF"] != "0"
    @active_mult = 1
    @base_fps = nil
    @saved_frameskip = nil
    @last_poll = 0.0
    @vp = nil
    @sprite = nil
    @bmp = nil
    @vp_w = 0
    @vp_h = 0

    module_function

    def mono
      Process.clock_gettime(Process::CLOCK_MONOTONIC)
    rescue Exception
      Time.now.to_f
    end

    def log_once(key, msg)
      @err_seen ||= {}
      return if @err_seen[key]
      @err_seen[key] = true
      begin
        $stderr.puts("PocketRM: 快进 #{msg}")
      rescue Exception
      end
    end

    def read_mult
      return 1 unless File.file?(FF_FILE)
      m = File.read(FF_FILE).strip.to_i
      return 1 if m < 2 || m > 4
      m
    rescue Exception
      1
    end

    def tick
      return unless @enabled
      now = mono
      return if now - @last_poll < POLL_INTERVAL
      @last_poll = now

      cur_fps = begin
        Graphics.frame_rate.to_i
      rescue Exception
        60
      end
      cur_fps = 60 unless cur_fps >= 15 && cur_fps <= 240

      if @base_fps.nil?
        @base_fps = cur_fps
      elsif @active_mult == 1 && cur_fps != @base_fps
        # 游戏自己在正常模式下改了 frame_rate 时跟随其基准
        @base_fps = cur_fps
      end
      @base_fps = 60 unless @base_fps && @base_fps >= 15

      m = read_mult
      apply_mult(m) if m != @active_mult
    rescue Exception => e
      log_once("tick-" + e.class.to_s + e.message.to_s, "轮询异常: #{e.class}: #{e.message}")
    end

    def apply_mult(m)
      prev = @active_mult
      if m == 1
        # 退出快进：恢复原基准帧率与原跳帧设置，隐藏角标
        Graphics.frame_rate = (@base_fps || 60)
        begin
          Graphics.frameskip = @saved_frameskip unless @saved_frameskip.nil?
        rescue Exception
        end
        hide_badge
      else
        if prev == 1
          # 刚进入快进：保存当前跳帧开关与基准帧率
          @base_fps = Graphics.frame_rate.to_i
          @base_fps = 60 unless @base_fps >= 15 && @base_fps <= 240
          @saved_frameskip = begin
            Graphics.frameskip
          rescue Exception
            false
          end
        end
        begin
          Graphics.frameskip = true
        rescue Exception
        end
        Graphics.frame_rate = @base_fps * m
        show_badge(m)
      end
      @active_mult = m
      $stderr.puts("PocketRM: 快进切换 -> #{m}x (frame_rate=#{m == 1 ? (@base_fps || 60) : (@base_fps * m)})")
    rescue Exception => e
      log_once("apply-" + e.class.to_s + e.message.to_s, "设置异常: #{e.class}: #{e.message}")
    end

    def ensure_overlay
      w = Graphics.width
      h = Graphics.height
      need_new = @vp.nil?
      begin
        need_new = true if @vp && @vp.disposed?
      rescue Exception
        need_new = true
      end
      if need_new || @vp_w != w || @vp_h != h
        dispose_overlay
        vp = Viewport.new(0, 0, w, h)
        vp.z = 100001
        @vp = vp
        sp = Sprite.new(vp)
        sp.z = 100001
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
        begin
          o.dispose unless o.disposed?
        rescue Exception
        end
      end
      begin
        @vp.dispose if @vp && !@vp.disposed?
      rescue Exception
      end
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

    def draw_triangle(bmp, x, cy, tw, th, color)
      tw.times do |dx|
        # 左宽右尖 = 向右播放三角形 ▶
        half = ((tw - dx) * (th / 2.0) / tw).round
        half = 1 if half < 1
        bmp.fill_rect(x + dx, cy - half, 1, half * 2, color)
      end
    end

    def draw_label(bmp, text, x_right, y_center, sc, color)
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

    def show_badge(mult)
      sp = ensure_overlay
      return unless sp
      gw = Graphics.width

      w = 92
      h = 34
      bmp = Bitmap.new(w, h)
      bmp.clear

      fill_rrect(bmp, 0, 0, w, h, 8, Color.new(14, 20, 30, 220))
      amber = Color.new(255, 196, 64, 255)
      draw_triangle(bmp, 10, h / 2, 11, 18, amber)
      draw_triangle(bmp, 24, h / 2, 11, 18, amber)

      draw_label(bmp, "#{mult}x", w - 9, h / 2.0, 3, Color.new(245, 248, 255, 255))

      old_bmp = sp.bitmap
      sp.bitmap = bmp
      @bmp = bmp
      begin
        old_bmp.dispose if old_bmp && !old_bmp.disposed?
      rescue Exception
      end
      sp.x = [gw - w - 10, 0].max
      sp.y = 10
      sp.visible = true
    rescue Exception => e
      log_once("draw-" + e.class.to_s + e.message.to_s, "角标绘制异常: #{e.class}: #{e.message}")
    end

    def hide_badge
      if @sprite
        @sprite.visible = false
      end
    rescue Exception
    end
  end

  # 同 003：alias 包装链替代 prepend，避免游戏脚本在 class << Input 中 alias update 形成递归环。
  class << Input
    unless method_defined?(:pocketrm_ff_orig_update)
      alias pocketrm_ff_orig_update update
    end
    def update
      r = pocketrm_ff_orig_update
      begin
        PocketRMFastForward.tick
      rescue Exception
      end
      r
    end
  end
rescue Exception
end
