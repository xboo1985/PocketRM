# encoding: utf-8
# PocketRM: Windows-only DLL / memory-hook compatibility for 魔力宝贝 (RGSS1).
#
# Several scripts from rpg.blue assume the Windows XP RGSS103J.dll process:
#   385:Base / 424:Base (Fux2::Win32Tools) call GetModuleHandle("RGSS103J.dll")
#   and raise 'wrong dll file' when it returns 0; 386:Sushi / 425:Sushi then
#   compute hook addresses from that handle and install machine-code hooks.
# On Linux mkxp-z these Win32API calls are unavailable and 000-win32-stub.rb
# turns them into no-op stubs returning 0, so module init aborts the whole
# script-load chain before the title screen.
#
# This patch gives stubbed Windows APIs safe non-zero placeholder values so
# the modules initialize cleanly while every memory hook remains a no-op, and
# disables the developer-only dialog export tool (405) whose top-level `exit`
# would terminate the game right before Main.

if defined?(Win32API)
  module PocketRMWindowsHandleCompat
    def call(*args)
      if @pocketrm_stubbed
        case @pocketrm_func.to_s
        when "GetModuleHandle", "GetModuleHandleA", "GetModuleHandleW"
          return 0x10000000
        when "GetProcAddress", "GetProcAddressA", "GetProcAddressW"
          return 0x20000000
        when "VirtualProtect", "VirtualProtectEx", "WriteProcessMemory", "ReadProcessMemory"
          return 1
        when "GetSystemMetrics", "GetSystemMetricsA", "GetSystemMetricsW"
          w = (defined?(Graphics) && Graphics.respond_to?(:width)) ? Graphics.width.to_i : 640
          h = (defined?(Graphics) && Graphics.respond_to?(:height)) ? Graphics.height.to_i : 480
          w = 640 if w <= 0
          h = 480 if h <= 0
          return args[0].to_i == 0 ? w : h
        when "GetWindowLong", "GetWindowLongA", "GetWindowLongW",
             "GetWindowLongPtr", "GetWindowLongPtrA", "GetWindowLongPtrW"
          return 0
        when "OnFocus"
          # 325:_Start gates ALL Input methods on this call; returning 0
          # would make every button permanently unpressed on the handheld.
          return 1
        end
      end
      super
    end
    alias Call call
  end
  Win32API.prepend(PocketRMWindowsHandleCompat)
end

if defined?($RGSS_SCRIPTS) && $RGSS_SCRIPTS.is_a?(Array)
  $RGSS_SCRIPTS.each do |entry|
    next unless entry.is_a?(Array) && entry.length > 3
    src = entry[3]
    next unless src.is_a?(String) && src.include?("export_all_dialogs")
    orig_encoding = src.encoding
    bytes = src.dup.force_encoding(Encoding::ASCII_8BIT)
    changed = false
    # Only the developer dialog-export tool has a bare top-level `exit` call;
    # running it would dump 999 maps and then terminate the game at load time.
    bytes = bytes.gsub(/^([ \t]*)dialog\.export_all_dialogs[ \t]*(?:\r?\n|\z)/) do
      changed = true
      nl = $&[/\r?\n/] || ""
      "#{$1}# dialog.export_all_dialogs disabled by PocketRM#{nl}"
    end
    bytes = bytes.gsub(/^([ \t]*)exit[ \t]*(?:\r?\n|\z)/) do
      changed = true
      nl = $&[/\r?\n/] || ""
      "#{$1}# exit disabled by PocketRM#{nl}"
    end
    entry[3] = bytes.force_encoding(orig_encoding) if changed
    if changed
      begin
        $stderr.puts("[PocketRM] Windows-only compat: disabled developer dialog export / exit")
        $stderr.flush
      rescue Exception
      end
    end
  end
end
