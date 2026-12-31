# encoding: utf-8
# PocketRM P0 崩溃归因：异常脚本行号打点 + Win32API 补丁顺序自检
#
# 为什么需要：
#   历史上多次闪退只留下 rc=1 / rc=139，session.log 尾部被截断或只剩告警，
#   例如 12-30 23:21:31 rc=1(65s) 与 12-30 06:05:52 rc=139(425s) 无法归因。
#   mkxp-z 用 evalHelper 加载 $RGSS_SCRIPTS，异常栈里的 path 形如
#   "272:  人物跟随:370"，因此 TracePoint(:raise) 可直接拿到脚本编号与行号。
#
# 开销控制：
#   - 仅在异常发生时触发；同一 0.2 秒内最多落盘一次，全程最多 40 条。
#   - 原子替换写入，不锁文件、不改游戏执行流程、不吞异常。
#   - 可用 POCKETRM_TRACE_LINES=0 关闭；输出路径由 POCKETRM_TRACE_FILE 指定。

module PocketRMTraceLines
  MAX_ENTRIES = 40
  MIN_INTERVAL = 0.2

  module_function

  def trace_path
    p = ENV["POCKETRM_TRACE_FILE"].to_s
    return p unless p.empty?
    save = ENV["POCKETRM_SAVE_DIR"].to_s
    return File.join(save, "logs", "last-line.txt") unless save.empty?
    nil
  end

  def record(exc, path, lineno)
    return if @count && @count >= MAX_ENTRIES
    now = Process.clock_gettime(Process::CLOCK_MONOTONIC) rescue Time.now.to_f
    return if @last_ts && (now - @last_ts) < MIN_INTERVAL
    @last_ts = now
    @count = (@count || 0) + 1
    fp = trace_path
    return unless fp
    msg = exc.message.to_s[0, 160].gsub(/[\r\n]+/, " ")
    line = "%s %s:%s (%s): %s" % [
      Time.now.strftime("%F %T"), path.to_s[0, 180], lineno.to_i,
      exc.class.to_s, msg
    ]
    begin
      dir = File.dirname(fp)
      Dir.mkdir(dir) unless File.directory?(dir)
      tmp = "#{fp}.tmp.#{Process.pid}"
      File.open(tmp, "wb") { |f| f.write(line + "\n") }
      File.rename(tmp, fp)
    rescue Exception
      begin
        File.unlink(tmp) if tmp && File.exist?(tmp)
      rescue Exception
      end
    end
  end
end

if ENV["POCKETRM_TRACE_LINES"].to_s != "0"
  begin
    tp = TracePoint.new(:raise) do |trace|
      begin
        PocketRMTraceLines.record(trace.raised_exception, trace.path, trace.lineno)
      rescue Exception
      end
    end
    tp.enable
    # TracePoint 被 GC 会静默 disable，必须由全局根持有引用
    $POCKETRM_TRACE_POINT = tp
  rescue Exception => e
    begin
      $stderr.puts("[PocketRM] trace line hook unavailable: #{e.class}")
    rescue Exception
    end
  end
end

# 补丁链顺序自检：000 / 018 / 025 多层 prepend 一旦被后续补丁改变顺序，
# 鼠标或 INI 兜底会静默失效。026 在所有补丁之后校验祖先链并打印明确告警。
if defined?(Win32API)
  ancestors = Win32API.singleton_class.ancestors.map(&:to_s)
  needed = ["PocketRMWin32NewHook", "PocketRMVirtualMouse"]
  missing = needed.reject { |m| ancestors.include?(m) }
  unless missing.empty?
    begin
      $stderr.puts("[PocketRM] Win32API patch order warning: missing #{missing.join(', ')} in singleton_class")
    rescue Exception
    end
  end
end
