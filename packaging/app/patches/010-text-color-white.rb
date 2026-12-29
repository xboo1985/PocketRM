# encoding: utf-8
# PocketRM: force Eagle message script text colors to opaque white.
# MESSAGE_EX.text_color reads palette pixels from custom windowskin PNGs; when
# those pixels are transparent (alpha=0) or dark, text vanishes on dark scenes
# (missing keyword chunks in dialogue and blank choice lists).
# Scope: only MESSAGE_EX.text_color (dialogue / choices / per-char sprites).
# Kept separate from 009 so it can be removed if colored keywords are wanted.

module PocketRMWhiteTextColorHook
  def text_color(n, windowskin = nil)
    Color.new(255, 255, 255, 255)
  end
end

module PocketRMWhiteTextBootHook
  def rgss_main(*args, &blk)
    begin
      if defined?(MESSAGE_EX) && MESSAGE_EX.respond_to?(:text_color)
        unless MESSAGE_EX.singleton_class.ancestors.include?(PocketRMWhiteTextColorHook)
          MESSAGE_EX.singleton_class.prepend(PocketRMWhiteTextColorHook)
        end
        $stderr.puts("[PocketRM] message text color forced to white")
        $stderr.flush
      end
    rescue Exception => e
      $stderr.puts("[PocketRM] white text hook error: #{e.class}: #{e}")
      $stderr.flush
    end
    super(*args, &blk)
  end
end

unless Object.ancestors.include?(PocketRMWhiteTextBootHook)
  Object.prepend(PocketRMWhiteTextBootHook)
end
