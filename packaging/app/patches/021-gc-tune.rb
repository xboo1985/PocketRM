# encoding: utf-8
# PocketRM 性能补丁：抑制 魔力宝贝 自带的 RM内存自动清理脚本 高频全量 GC。
#
# 真机证据（RG DS Plus / mkxp-z 内嵌 MRI Ruby 3.1.3）：
#   004:RM内存自动清理脚本（Scripts.rxdata 第 447 项）以 GC_FREQ = 1 启动
#   后台线程 loop { GC.start; sleep(1) }，并且给 Graphics.transition / freeze
#   挂了 GC.start。在 GVL 下每秒一次全量 mark+sweep 会独占主线程约 100~160ms，
#   直接吃掉 56fps 下近 10 帧的时间预算，表现为周期性顿挫与整体运行缓慢。
#   实测后台 GC 线程占 16% 单核 CPU（8 秒 1.28s utime）。
#
# 处理：仅针对标题为「RM内存自动清理脚本」且实际参与执行的脚本体，
#   1) GC_FREQ = 1        -> GC_FREQ = 30（低频兜底；Ruby 3.1 自身有自动 GC）
#   2) GC_TRANSITION = true -> false（避免场景切换时叠加全量 GC）
#   3) GC.start           -> GC.start(full_mark: false, immediate_sweep: false)
#      （增量标记/延迟清扫，单次停顿从几十~上百 ms 降到几 ms）
# 按字节替换，保留原 encoding（GBK/UTF-8 字符串不受影响）。

if defined?($RGSS_SCRIPTS) && $RGSS_SCRIPTS.is_a?(Array)
  scripts = 0
  edits = 0
  $RGSS_SCRIPTS.each do |entry|
    next unless entry.is_a?(Array) && entry.length > 3
    title = entry[1].to_s.dup.force_encoding(Encoding::ASCII_8BIT)
    next unless title.include?("RM内存自动清理脚本".b)
    src = entry[3]
    next unless src.is_a?(String)

    orig_encoding = src.encoding
    bytes = src.dup.force_encoding(Encoding::ASCII_8BIT)
    # 跳过被 =begin/=end 整段注释掉的重复脚本副本（注意 "#=begin" 不是块注释）
    next unless bytes.include?("GC_FREQ = 1".b)
    bpos = bytes.index(/\n=begin\b/n)
    if bpos
      gpos = bytes.index("GC_FREQ = 1".b)
      next if gpos && bpos < gpos && bytes.index("=end".b, gpos)
    end

    changed = false
    edits += bytes.scan("GC_FREQ = 1".b).size
    changed = true if bytes.gsub!("GC_FREQ = 1".b, "GC_FREQ = 30".b)
    edits += bytes.scan("GC_TRANSITION = true".b).size
    changed = true if bytes.gsub!("GC_TRANSITION = true".b, "GC_TRANSITION = false".b)
    edits += bytes.scan(/GC\.start\b/n).size
    changed = true if bytes.gsub!(/GC\.start\b/n, "GC.start(full_mark: false, immediate_sweep: false)".b)

    next unless changed
    entry[3] = bytes.force_encoding(orig_encoding)
    scripts += 1
  end
  begin
    if scripts > 0
      $stderr.puts("[PocketRM] GC tuning: throttled #{edits} site(s) in #{scripts} script(s)")
    else
      $stderr.puts("[PocketRM] GC tuning: no matching script")
    end
    $stderr.flush
  rescue Exception
  end
end
