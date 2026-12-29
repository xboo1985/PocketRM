# PocketRM: compatibility for PC scripts written for the RGD player.
# RGD's native DLL adds Graphics#vsync, Font.default_pixel / #pixel and Input
# key-binding helpers (used by "F1 Game Config for RGD" / Cirno::Persistence and
# Cong's Easy Menu in Deteriorate1). Only define methods when absent.

module PocketRMRgdCompat
  module_function

  VK_NAMES = {
    13 => "Enter", 16 => "Shift", 17 => "Ctrl", 20 => "CapsLock", 27 => "Esc",
    32 => "Space", 33 => "PageUp", 34 => "PageDown", 37 => "Left", 38 => "Up",
    39 => "Right", 40 => "Down", 65 => "A", 67 => "C", 68 => "D", 69 => "E",
    81 => "Q", 83 => "S", 87 => "W", 88 => "X", 90 => "Z"
  }.freeze

  def default_keys_for(flag)
    if defined?(Cirno::Persistence) && Cirno::Persistence.respond_to?(:default_key_mapping)
      begin
        m = Cirno::Persistence.default_key_mapping[flag.to_s]
        return m.dup if m && !m.empty?
      rescue StandardError
      end
    end
    fallback = {
      "Up" => [38], "Down" => [40], "Left" => [37], "Right" => [39],
      "A" => [16], "B" => [27, 88], "C" => [13, 32], "X" => [65],
      "Y" => [83], "Z" => [68], "L" => [33], "R" => [34]
    }
    (fallback[flag.to_s] || []).dup
  end
end

module PocketRMRgdGraphicsHook
  # Handheld stays on its native fullscreen DRM surface: ignore fullscreen=false
  # (RGD config defaults to false when Win32 ini APIs are unavailable).
  def fullscreen=(value)
    return if value == false || value.nil?
    super(value)
  end

  def resize_window(w, h, *args)
    return if w == width && h == height
    super(w, h, *args)
  end
end

Graphics.singleton_class.prepend(PocketRMRgdGraphicsHook) unless
  Graphics.singleton_class.ancestors.include?(PocketRMRgdGraphicsHook)

unless Graphics.respond_to?(:vsync=)
  Graphics.instance_variable_set(:@pocketrm_vsync, false)
  Graphics.define_singleton_method(:vsync=) { |val| @pocketrm_vsync = (val ? true : false) }
  Graphics.define_singleton_method(:vsync) { @pocketrm_vsync }
end

unless Font.respond_to?(:default_pixel=)
  Font.instance_variable_set(:@pocketrm_default_pixel, false)
  Font.define_singleton_method(:default_pixel=) { |val| @pocketrm_default_pixel = (val ? true : false) }
  Font.define_singleton_method(:default_pixel) { @pocketrm_default_pixel }
end

unless Font.method_defined?(:pixel=)
  Font.class_eval do
    define_method(:pixel=) { |val| @pocketrm_pixel = (val ? true : false) }
    define_method(:pixel) { @pocketrm_pixel }
  end
end

unless Audio.respond_to?(:setup_midi)
  Audio.define_singleton_method(:setup_midi) { nil }
end

unless Input.respond_to?(:get_keys_from_flag)
  Input.define_singleton_method(:get_keys_from_flag) do |flag|
    PocketRMRgdCompat.default_keys_for(flag)
  end
end

unless Input.respond_to?(:set_keys_from_flag)
  Input.define_singleton_method(:set_keys_from_flag) do |_flag, _codes|
    nil
  end
end

unless Input.respond_to?(:get_key_name)
  Input.define_singleton_method(:get_key_name) do |code|
    PocketRMRgdCompat::VK_NAMES[code.to_i] || code.to_i.to_s
  end
end

unless Input.respond_to?(:recent_triggered)
  Input.define_singleton_method(:recent_triggered) { 0 }
end

# The game's RGD save-screenshot snippet overrides Bitmap#_dump / Bitmap._load
# with a call to RGD-only Bitmap#process_color. After scripts finish loading
# (rgss_main), replace them with mkxp-z native raw_data based serialization.
module PocketRMRgdMarshalHook
  def rgss_main(*args, &blk)
    begin
      Bitmap.class_eval do
        def _dump(limit)
          [width, height, Zlib::Deflate.deflate(raw_data)].pack("LLa*")
        end

        def self._load(str)
          w, h, zdata = str.unpack("LLa*")
          return nil if w.to_i <= 0 || h.to_i <= 0
          bmp = Bitmap.new(w, h)
          bmp.raw_data = Zlib::Inflate.inflate(zdata)
          bmp
        end
      end
    rescue Exception => e
      $stderr.puts("[PocketRM] rgd bitmap marshal setup error: #{e.class}: #{e}")
    end
    super(*args, &blk)
  end
end

unless Object.ancestors.include?(PocketRMRgdMarshalHook)
  Object.prepend(PocketRMRgdMarshalHook)
end

$stderr.puts("[PocketRM] RGD player compatibility methods ready")
$stderr.flush
