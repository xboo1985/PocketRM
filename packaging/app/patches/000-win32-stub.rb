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
# 做法：给 initialize 包一层 rescue，加载失败就记成"哑对象"。
# 大多数哑对象 call 返回 0；但 INI 读写（GetPrivateProfileInt / WritePrivateProfileString）
# 不能返回死 0——King Exit 的「155:音量調整」用 GetPrivateProfileInt('AudioVol','BGM',100,...)
# 读取 BGM/BGS/SE/ME 四个主音量，若返回 0 会把全部音量设成 0（整局无声）。
# 这里对 INI 读写用纯 Ruby 实现真正的读写：键不存在返回传入的默认值，写入返回非 0 成功，
# 并把 ini 存到该游戏独立的存档目录（避免污染 runtime/ 下共享的 Game.ini）。
# 真能加载的 DLL 仍然走 mkxp-z 原实现，行为完全不变。
#
# 这个文件通过 mkxp.json 的 preloadScript 在游戏脚本之前执行，不要改名。

if defined?(Win32API)
  module PocketRMWin32Ini
    module_function

    def ini_path(filename)
      fn = filename.to_s
      fn = "Game.ini" if fn.empty? || fn.include?("\x00")
      # 只取文件名，防止 ../ 逃逸
      base = File.basename(fn.tr("\\", "/"))
      base = "Game.ini" if base.empty? || base == "." || base == ".."
      dir = ENV["POCKETRM_SAVE_DIR"] || ENV["HOME"] || Dir.pwd
      File.join(dir, base)
    end

    def read_int(args)
      section  = args[0].to_s
      key      = args[1].to_s
      default  = args.length > 2 ? args[2].to_i : 0
      filename = args.length > 3 ? args[3] : "Game.ini"
      val = read_raw(ini_path(filename), section, key)
      return default if val.nil? || val.strip.empty?
      # 与 GetPrivateProfileInt 一致：十进制整数（允许负号），解析失败回落默认值
      m = val.strip[/\A[+-]?\d+/]
      m ? m.to_i : default
    rescue Exception
      default
    end

    def write_str(args)
      section = args[0].to_s
      key     = args[1].to_s
      value   = args.length > 2 && !args[2].nil? ? args[2].to_s : nil
      path    = ini_path(args.length > 3 ? args[3] : "Game.ini")
      data = {}
      order = []
      if File.file?(path)
        cur = ""
        File.foreach(path) do |line|
          s = line.strip
          next if s.empty? || s.start_with?(";", "#")
          if s =~ /\A\[(.*)\]\z/
            cur = $1.strip
            unless data.key?(cur)
              data[cur] = {}
              order << cur
            end
          elsif s.include?("=")
            k, v = s.split("=", 2)
            (data[cur] ||= {})[k.strip] = v.to_s.strip
          end
        end
      end
      # Windows 语义：value 为 nil 删除整个 section，key 为 nil 删除指定键；常规为写键值
      if value.nil? && key.empty?
        data.delete(section)
      elsif value.nil?
        (data[section] || {}).delete(key)
      else
        unless data.key?(section)
          data[section] = {}
          order << section
        end
        data[section][key] = value
      end
      out = []
      order.each do |sec|
        next unless data.key?(sec)
        out << "[#{sec}]\n"
        data[sec].each { |k, v| out << "#{k}=#{v}\n" }
        out << "\n"
      end
      File.open(path, "wb") { |f| f.write(out.join) }
      1
    rescue Exception
      0
    end

    def read_raw(path, section, key)
      return nil unless File.file?(path)
      cur = nil
      File.foreach(path) do |line|
        s = line.strip
        next if s.empty? || s.start_with?(";", "#")
        if s =~ /\A\[(.*)\]\z/
          cur = $1.strip
        elsif cur && cur.casecmp(section) == 0 && s.include?("=")
          k, v = s.split("=", 2)
          return v.strip if k.strip.casecmp(key) == 0
        end
      end
      nil
    end
  end

  # 窗口/矩形类 Win32API 兜底：很多日系脚本（全屏切换、窗口居中等）把
  # SystemParametersInfo(0x30) / GetWindowRect / GetClientRect 的返回值当 BOOL 判断，
  # 返回 0 时函数返回 nil，随后对 nil 调 .width 就 NoMethodError 崩在脚本加载阶段
  # （Fanastasis 脚本 199「エセフルスクリーン」正是这样崩的）。
  # 这里在脚本传入的可变字符串缓冲里写入有效矩形，并返回非 0 表示成功。
  module PocketRMWin32Rect
    module_function

    def screen_wh
      w = 640
      h = 480
      begin
        if defined?(Graphics)
          gw = Graphics.width.to_i
          gh = Graphics.height.to_i
          w = gw if gw > 0
          h = gh if gh > 0
        end
      rescue Exception
      end
      [w, h]
    end

    # 往 Win32API 'p' 参数的 Ruby String 缓冲写入 4 个小端 long；字符串被冻结时安全忽略
    def write_rect(buf)
      return unless buf.is_a?(String)
      w, h = screen_wh
      data = [0, 0, w, h].pack("l4")
      begin
        if buf.bytesize < 16
          buf << ("\x00" * (16 - buf.bytesize)) unless buf.frozen?
        end
        buf[0, 16] = data
      rescue Exception
      end
      w
    end

    def write_int(buf, val)
      return unless buf.is_a?(String)
      begin
        buf[0, 4] = [val].pack("l")
      rescue Exception
      end
    end
  end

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
      if @pocketrm_stubbed
        case @pocketrm_func.to_s
        when "GetPrivateProfileInt", "GetPrivateProfileIntA", "GetPrivateProfileIntW"
          return PocketRMWin32Ini.read_int(args)
        when "WritePrivateProfileString", "WritePrivateProfileStringA", "WritePrivateProfileStringW"
          return PocketRMWin32Ini.write_str(args)
        when "SystemParametersInfo", "SystemParametersInfoA", "SystemParametersInfoW"
          # 0x30 = SPI_GETWORKAREA，其余带矩形缓冲的查询同样给桌面矩形；小缓冲写单个 int
          buf = args[2]
          w = PocketRMWin32Rect.write_rect(buf)
          PocketRMWin32Rect.write_int(buf, w) if buf.is_a?(String) && buf.bytesize < 16
          return 1
        when "GetWindowRect", "GetClientRect"
          buf = args[1]
          w = PocketRMWin32Rect.write_rect(buf)
          PocketRMWin32Rect.write_int(buf, w) if buf.is_a?(String) && buf.bytesize < 16
          return 1
        when "GetDesktopWindow", "FindWindow", "FindWindowA", "FindWindowW"
          return 1   # 给非 0 的假窗口句柄，避免上层脚本因 hwnd==0 走空分支
        when "SetWindowPos", "SetForegroundWindow", "ShowWindow", "MoveWindow", "SetWindowPosA", "SetWindowPosW"
          return 1   # 窗口移动/置前在掌机上无需真做，但返回成功避免脚本弹蜂鸣或报错
        end
        return 0
      end
      pocketrm_call_orig(*args)
    end
    alias_method :Call, :call
  end

  # 兼容 Kawariki 等第三方 preload：它们在补丁阶段才 require 自己的 Win32API 实现并用
  # self.new 返回 lambda；未实现的 stub lambda 末尾是 puts（返回 nil），而 Ruby 中 nil != 0 为真，
  # 会让脚本把未写入的矩形当成成功返回（例如桌面宽高读成 0x0，把窗口尺寸候选列表全删空）。
  # 用 singleton_class.prepend 包住 new（prepend 在祖先链中优先于后续重定义的 self.new），
  # 让矩形、INI、窗口句柄与控制类调用在第三方接管后依然返回写入有效缓冲的真实结果。
  module PocketRMWin32NewHook
    def new(dllname, func, *rest)
      fn = func.to_s
      case fn
      when "SystemParametersInfo", "SystemParametersInfoA", "SystemParametersInfoW"
        return ->(*a) do
          buf = a[2]
          w = PocketRMWin32Rect.write_rect(buf)
          PocketRMWin32Rect.write_int(buf, w) if buf.is_a?(String) && buf.bytesize < 16
          1
        end
      when "GetWindowRect", "GetWindowRectA", "GetWindowRectW", "GetClientRect", "GetClientRectA", "GetClientRectW"
        return ->(*a) do
          buf = a[1]
          w = PocketRMWin32Rect.write_rect(buf)
          PocketRMWin32Rect.write_int(buf, w) if buf.is_a?(String) && buf.bytesize < 16
          1
        end
      when "GetDesktopWindow", "FindWindow", "FindWindowA", "FindWindowW"
        return ->(*a) { 1 }
      when "SetWindowPos", "SetWindowPosA", "SetWindowPosW", "SetForegroundWindow", "SetForegroundWindowA", "SetForegroundWindowW", "ShowWindow", "MoveWindow", "MoveWindowA", "MoveWindowW"
        return ->(*a) { 1 }
      when "GetPrivateProfileInt", "GetPrivateProfileIntA", "GetPrivateProfileIntW"
        return ->(*a) { PocketRMWin32Ini.read_int(a) }
      when "WritePrivateProfileString", "WritePrivateProfileStringA", "WritePrivateProfileStringW"
        return ->(*a) { PocketRMWin32Ini.write_str(a) }
      end
      super(dllname, func, *rest)
    end
  end
  Win32API.singleton_class.prepend(PocketRMWin32NewHook)
end
