# encoding: utf-8
# PocketRM: 摇杆虚拟鼠标 → Win32API 鼠标桥接（魔力宝贝「完整鼠标系统」等）
#
# 现象：魔力宝贝 390/403/406/410 的 66RPG 鼠标系统完全走 Windows user32 API：
#   $ShowCursor     = Win32API.new("user32", "ShowCursor", 'i', 'l')
#   $GetCursorPos   = Win32API.new("user32", "GetCursorPos", 'p', 'i')
#   $ScreenToClient = Win32API.new("user32", "ScreenToClient", 'ip', 'i')
#   $GetKeyState    = Win32API.new("user32", "GetKeyState", 'i', 'i')
#   Mouse.update 里：
#     point_var = [0, 0].pack('ll')
#     $GetCursorPos.call(point_var) != 0 && $ScreenToClient.call(...) != 0
#     left_down = $GetKeyState.call(0x01); if left_down[7] == 1 ...
# 掌机 Linux 无 user32，000-win32-stub.rb 把这些调用全部兜底成 0：光标恒在 (0,0)，
# 左/右键永远不成立，游戏内鼠标精灵（Graphics/Icons/鼠标）动不了也点不了。
#
# 做法：pocketrm-hotkeys.py 读唯一物理摇杆 ABS_X/ABS_Y（RG DS Plus 的 ABS_RX/ABS_RY
# 是空 ADC 通道，会漂移，绝不读取），按 640×480 逻辑坐标积分光标，把
#   "enabled x y buttons\n"  原子写到 $POCKETRM_VMOUSE_STATE；
# 本补丁在游戏脚本加载前通过 Win32API.singleton_class.prepend 优先拦截鼠标函数，
# 把虚拟光标与按下摇杆(左键)/L2(右键) 状态喂给游戏原有 Mouse 模块，游戏脚本零改动。
#
# 按键：摇杆=移动光标，按下摇杆(L3/R3 任一，适配单摇杆机型)=左键，L2=右键，SELECT+L=开关虚拟鼠标（默认开）。
# 关闭后 Win32API 鼠标调用回落到 000 的 stub（摇杆继续做方向键）。
# 仅当存在 $POCKETRM_VMOUSE_STATE 时生效，不影响其他游戏与其他 Win32API 调用。

if defined?(Win32API) && !ENV["POCKETRM_VMOUSE_STATE"].to_s.empty?
  module PocketRMVirtualMouse
    FUNCTIONS = {
      "getcursorpos"    => "GetCursorPos",
      "screentoclient"  => "ScreenToClient",
      "showcursor"      => "ShowCursor",
      "getkeystate"     => "GetKeyState",
      "getasynckeystate" => "GetAsyncKeyState",
      "setcursorpos"    => "SetCursorPos"
    }

    module_function

    def function_name(dllname, func)
      dll = dllname.to_s.downcase
      return nil unless dll.empty? || dll == "user32" || dll == "user32.dll"
      FUNCTIONS[func.to_s.downcase]
    end

    # 状态文件由守护每 16ms 原子替换，仅 15 字节；按内容缓存避免同帧重复解析，
    # 不依赖文件系统时间戳精度。
    def state
      path = ENV["POCKETRM_VMOUSE_STATE"].to_s
      return nil if path.empty?
      raw = File.read(path)
      return @cache_val if @cache_path == path && @cache_raw == raw
      parts = raw.strip.split(/\s+/)
      return nil unless parts.length == 4
      val = [parts[0].to_i == 1, parts[1].to_i, parts[2].to_i, parts[3].to_i]
      @cache_path, @cache_raw, @cache_val = path, raw, val
      val
    rescue Exception
      nil
    end

    def dispatch(func, args)
      st = state
      return 0 unless st && st[0]
      _, x, y, buttons = st
      case func
      when "GetCursorPos"
        buf = args[0]
        # 魔力宝贝用 [0, 0].pack('ll') 分配 8 字节缓冲，再 unpack('ll') 读取
        if buf.is_a?(String) && !buf.frozen? && buf.bytesize >= 8
          buf[0, 8] = [x, y].pack("ll")
        end
        return 1
      when "ScreenToClient", "SetCursorPos"
        # GetCursorPos 已直接给出 640×480 逻辑坐标（与 @mouse_sprite.x/y 同系），无需再换算
        return 1
      when "ShowCursor"
        # 游戏自己绘制鼠标精灵，系统光标保持隐藏
        return 0
      when "GetKeyState"
        vk = args[0].to_i
        # 魔力宝贝 Mouse.update 用 left_down[7] == 1 判断按下；-128 (0xFFFFFF80)
        # 的位 7 为 1，且不在 0..1 内，也满足 Input.getstate 的 Windows 语义。
        if (vk == 0x01 && (buttons & 1) != 0) || (vk == 0x02 && (buttons & 2) != 0)
          return -128
        end
        return 0
      when "GetAsyncKeyState"
        vk = args[0].to_i
        # 全键盘脚本 Input.getkey 用 & 0x01 == 1，W17Input.press? 用 != 0；
        # Windows 按下返回 0x8001 (-32767)，同时满足两者。
        if (vk == 0x01 && (buttons & 1) != 0) || (vk == 0x02 && (buttons & 2) != 0)
          return -32767
        end
        return 0
      end
      0
    end
  end

  class PocketRMVirtualMouseAPI
    def initialize(func)
      @pocketrm_vmouse_func = func
    end

    def call(*args)
      PocketRMVirtualMouse.dispatch(@pocketrm_vmouse_func, args)
    end
    alias Call call
  end

  # 000-win32-stub.rb 已 prepend PocketRMWin32NewHook；后 prepend 的模块
  # 在祖先链更前，鼠标函数先被这里接管，其余函数照常 super 到 000。
  module PocketRMVirtualMouseNewHook
    def new(dllname, func, *rest)
      canon = PocketRMVirtualMouse.function_name(dllname, func)
      return PocketRMVirtualMouseAPI.new(canon) if canon
      super(dllname, func, *rest)
    end
  end
  Win32API.singleton_class.prepend(PocketRMVirtualMouseNewHook)

  begin
    $stderr.puts("[PocketRM] virtual mouse: stick -> Win32API cursor (#{ENV['POCKETRM_VMOUSE_STATE']})")
    $stderr.flush
  rescue Exception
  end
end
