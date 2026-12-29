# encoding: utf-8
# PocketRM: invalid UTF-8 byte sequence compatibility for MRI Ruby 3.x.
#
# Cause: mkxp-z binding-mri.cpp sets default_external/default_internal to UTF-8
# and tags decoded RGSS script strings as UTF-8 (rb_utf8_str_new_cstr). XP-era
# scripts may contain bytes that are not valid UTF-8, e.g. UTF-8-encoded UTF-16
# surrogate halves (ED A0 B5 ...) inside heredoc credit text. Ruby 1.8 treated
# source as raw bytes, but MRI Ruby 3.x rejects such bytes at compile time:
#   "-e:in `eval': 229:星球大战:58: invalid multibyte char (UTF-8) (SyntaxError)"
#
# This preload sanitizes ONLY invalid UTF-8 byte sequences into U+FFFD, leaving
# every valid byte (including GBK/Shift_JIS text already valid as UTF-8 and all
# string literals) untouched, and restores the original encoding tag.
# Valid scripts are returned unmodified.

if defined?($RGSS_SCRIPTS) && $RGSS_SCRIPTS.is_a?(Array) && RUBY_VERSION >= "3.0"
  module PocketRInvalidUtf8
    REPLACEMENT = "\xEF\xBF\xBD".b.freeze

    module_function

    # Returns the length of a valid UTF-8 character starting at bytes[i], or 0.
    def valid_char_len(bytes, i)
      b0 = bytes[i]
      return 1 if b0 < 0x80

      case b0
      when 0xC2..0xDF then n = 2
      when 0xE0..0xEF then n = 3
      when 0xF0..0xF4 then n = 4
      else return 0
      end
      return 0 if i + n > bytes.length
      (1...n).each do |k|
        return 0 unless (bytes[i + k] & 0xC0) == 0x80
      end

      cp = case n
           when 2
             ((b0 & 0x1F) << 6) | (bytes[i + 1] & 0x3F)
           when 3
             ((b0 & 0x0F) << 12) | ((bytes[i + 1] & 0x3F) << 6) | (bytes[i + 2] & 0x3F)
           else
             ((b0 & 0x07) << 18) | ((bytes[i + 1] & 0x3F) << 12) |
               ((bytes[i + 2] & 0x3F) << 6) | (bytes[i + 3] & 0x3F)
           end
      return 0 if cp >= 0xD800 && cp <= 0xDFFF # surrogate halves are illegal in UTF-8
      return 0 if cp > 0x10FFFF
      return 0 if (n == 2 && cp < 0x80) || (n == 3 && cp < 0x800) || (n == 4 && cp < 0x10000)
      n
    end

    def sanitize(source)
      raw = source.to_s.dup
      orig_encoding = raw.encoding
      return [source, 0] if raw.force_encoding(Encoding::UTF_8).valid_encoding?

      bytes = raw.b.bytes
      out = "".b
      changed = 0
      i = 0
      while i < bytes.length
        n = valid_char_len(bytes, i)
        if n > 0
          out << bytes[i, n].pack("C*")
          i += n
        else
          out << REPLACEMENT
          changed += 1
          i += 1
          i += 1 while i < bytes.length && (bytes[i] & 0xC0) == 0x80
        end
      end
      [out.force_encoding(orig_encoding), changed]
    end
  end

  scripts = 0
  seqs = 0
  $RGSS_SCRIPTS.each do |entry|
    next unless entry.is_a?(Array) && entry.length > 3
    src = entry[3]
    next unless src.is_a?(String)
    new_src, n = PocketRInvalidUtf8.sanitize(src)
    if n > 0
      entry[3] = new_src
      scripts += 1
      seqs += n
    end
  end
  if seqs > 0
    begin
      $stderr.puts("[PocketRM] Invalid UTF-8 sequence compat: sanitized #{seqs} sequence(s) in #{scripts} script(s)")
      $stderr.flush
    rescue Exception
    end
  end
end
