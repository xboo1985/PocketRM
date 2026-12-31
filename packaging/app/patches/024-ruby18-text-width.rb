# encoding: utf-8
# PocketRM: Ruby 1.8 byte-based String#size text-width compatibility.
#
# In Ruby 1.8 (RGSS1 / XP), String#size counted bytes: a GBK Chinese glyph
# occupied 2 units, an ASCII glyph 1 unit. Scripts therefore computed draw_text
# widths as `text.size * 6` (6 px per half-width unit). Under MRI Ruby 3.x with
# UTF-8 script source, String#size counts characters, so every Chinese glyph is
# counted as 1 unit and the computed width is halved, causing overlapping or
# clipped help text.
#
# Full 477-script audit: exactly 40 `text.size*6` sites, all in
# 136:Window_Help乔西 (help text for item/skill/equipment phrases such as
# "价格：", "范围：", "消耗SP：", "命中率："). No other script uses .size*6 for
# text layout, and no script relies on frozen-string mutation, removed
# String#each / String#to_a / Hash#index / Array#choice / File.exists? or
# Object#taint, so the rest of the Ruby 1.8 -> 3.x API surface is already
# covered by 012-023.
#
# Replace each site with a double-width count for non-ASCII glyphs, restoring
# the exact Ruby 1.8 half-width-unit layout. Byte-level substitution preserves
# the original script encoding and CRLF line endings.

if defined?($RGSS_SCRIPTS) && $RGSS_SCRIPTS.is_a?(Array)
  old_bytes = "text.size*6".b
  new_bytes = "(text.gsub(/[^\\x00-\\x7f]/, '  ').size*6)".b
  scripts = 0
  changed = 0
  $RGSS_SCRIPTS.each do |entry|
    next unless entry.is_a?(Array) && entry.length > 3
    src = entry[3]
    next unless src.is_a?(String)
    bytes = src.dup.force_encoding(Encoding::ASCII_8BIT)
    next unless bytes.include?(old_bytes) && bytes.include?("draw_text".b)

    n = bytes.scan(old_bytes).size
    bytes.gsub!(old_bytes, new_bytes)
    entry[3] = bytes.force_encoding(src.encoding)
    scripts += 1
    changed += n
  end
  if changed > 0
    begin
      $stderr.puts("[PocketRM] Ruby 1.8 text width compat: rewrote #{changed} site(s) in #{scripts} script(s)")
      $stderr.flush
    rescue Exception
    end
  end
end
