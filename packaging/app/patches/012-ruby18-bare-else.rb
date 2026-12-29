# encoding: utf-8
# PocketRM: Ruby 1.8 "begin/else without rescue" compatibility for MRI Ruby 3.x.
#
# Cause: 魔力宝贝 (RPG Maker XP) script 131 "物品完美美化版" uses a Ruby 1.8
# construct: a bare `else` inside a method with no preceding `if`/`begin`
# (lines 107 and 304). Ruby 1.8 accepted it as an implicit begin/else block
# (warning only); MRI Ruby 3.1 raises SyntaxError "else without rescue is
# useless" for the whole script bundle, so the game quits right after the
# 011 nil-self patch lets script loading reach #131.
#
# Fix: rewrite ONLY those two verified bare `else` lines into `ensure`,
# which is legal inside `def ... end` in Ruby 3.x and keeps the same end/begin
# nesting and the same runtime order (body runs, then the ensure block runs).
# Matched by exact surrounding call text so no other script is touched, and
# processed as ASCII-8BIT so GBK/Shift_JIS bytes remain byte-for-byte intact.

if defined?($RGSS_SCRIPTS) && $RGSS_SCRIPTS.is_a?(Array) && RUBY_VERSION >= "3.0"
  module PocketRMRuby18BareElse
    NOENC = Regexp::NOENCODING
    PATTERNS = [
      # 131:物品完美美化版 (lines 107, 304) and one other script
      Regexp.new(
        '(^([ \t]*@help_window\\.set_text\\(text, 0, true, self\\.item, [^\\r\\n]*\\))([^\\r\\n]*)\\r?\\n)([ \\t]*)else\\b',
        NOENC
      ),
      # 132:物品完美美化版1 (line 261), after a commented-out #=begin block
      Regexp.new(
        '(^([ \t]*@help_window\\.set_pos_1\\(x,y,292,self\\.oy,self\\.index,@column_max\\))([^\\r\\n]*)\\r?\\n(?:[ \\t]*\\r?\\n)*)([ \\t]*)else\\b',
        NOENC
      )
    ].freeze

    module_function

    def rewrite(source)
      raw = source.to_s.dup
      orig_encoding = raw.encoding
      out = raw.force_encoding(Encoding::ASCII_8BIT)
      changed = 0
      PATTERNS.each do |pattern|
        out = out.gsub(pattern) do
          changed += 1
          "#{$1}#{$4}ensure"
        end
      end
      [out.force_encoding(orig_encoding), changed]
    end
  end

  scripts = 0
  lines_changed = 0
  $RGSS_SCRIPTS.each do |entry|
    next unless entry.is_a?(Array) && entry.length > 3
    src = entry[3]
    next unless src.is_a?(String)
    new_src, n = PocketRMRuby18BareElse.rewrite(src)
    if n > 0
      entry[3] = new_src
      scripts += 1
      lines_changed += n
    end
  end
  if lines_changed > 0
    begin
      $stderr.puts("[PocketRM] Ruby 1.8 bare-else compat: rewrote #{lines_changed} line(s) in #{scripts} script(s)")
      $stderr.flush
    rescue Exception
    end
  end
end
