# encoding: utf-8
# PocketRM: Ruby 1.8 -> MRI Ruby 3.x legacy syntax compatibility.
#
# Applied to $RGSS_SCRIPTS[i][3] before game scripts are evaluated. Handles four
# XP-era constructs that Ruby 3.x rejects at compile time:
#   1. Indented `=end` closing a =begin/=end block comment (must be column 0).
#   2. Backslash + CRLF continuation before a parenthesized argument list
#      (`File.open\` + CRLF + `("a.txt","r")`): Ruby 1.8 folded the backslash
#      and called the method with the next line's arguments; Ruby 3.x treats
#      the parentheses as a separate expression. Fold the two lines into one.
#   3. Space between a method name and `(` (`obj.call (1, 2)`): Ruby 3.x parses
#      the parenthesized comma list as a single argument expression.
#   4. `when expr:` (colon after when): legal in Ruby 1.8, SyntaxError in 3.x.
#
# Bare `else` without `rescue` is handled separately by 012-ruby18-bare-else.rb
# using exact script context, so legitimate if/else blocks are never touched.
#
# All matching runs on ASCII-8BIT bytes so GBK/Shift_JIS script text is never
# decoded and stays byte-for-byte intact.

if defined?($RGSS_SCRIPTS) && $RGSS_SCRIPTS.is_a?(Array) && RUBY_VERSION >= "3.0"
  module PocketRRuby18Syntax
    NOENC = Regexp::NOENCODING

    INDENTED_END = Regexp.new('^[ \t]+=end\b', NOENC).freeze
    BACKSLASH_CRLF = Regexp.new("\\\\\r\n", NOENC).freeze
    CALL_SPACE = Regexp.new('(\.[A-Za-z_]\w*[?!]?)[ \t]+\(', NOENC).freeze
    WHEN_COLON = Regexp.new('^([ \t]*when\b[^\r\n]*?):[ \t]*(\r?\n|\z)', NOENC).freeze

    module_function

    def rewrite(source)
      raw = source.to_s.dup
      orig_encoding = raw.encoding
      text = raw.force_encoding(Encoding::ASCII_8BIT)
      changed = 0

      if text.include?("=end".b)
        text = text.gsub(INDENTED_END) do |m|
          changed += 1
          m.lstrip
        end
      end
      if text.include?("\\\r\n".b)
        text = text.gsub(BACKSLASH_CRLF) do
          changed += 1
          ""
        end
      end
      if text.include?(" (".b)
        text = text.gsub(CALL_SPACE) do
          changed += 1
          "#{$1}("
        end
      end
      if text.include?("when".b)
        text = text.gsub(WHEN_COLON) do
          changed += 1
          "#{$1}#{$2}"
        end
      end
      [text.force_encoding(orig_encoding), changed]
    end
  end

  scripts = 0
  lines_changed = 0
  $RGSS_SCRIPTS.each do |entry|
    next unless entry.is_a?(Array) && entry.length > 3
    src = entry[3]
    next unless src.is_a?(String)
    new_src, n = PocketRRuby18Syntax.rewrite(src)
    if n > 0
      entry[3] = new_src
      scripts += 1
      lines_changed += n
    end
  end
  if lines_changed > 0
    begin
      $stderr.puts("[PocketRM] Ruby 1.8 legacy syntax compat: rewrote #{lines_changed} line(s) in #{scripts} script(s)")
      $stderr.flush
    rescue Exception
    end
  end
end
