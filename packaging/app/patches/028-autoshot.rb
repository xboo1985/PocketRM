# 028-autoshot.rb -- 无人值守自动测试的画面取证补丁（诊断专用）
#
# 仅当存档 logs 目录存在 .autoshot 标记文件时启用（auto-test.py 写入并清理），
# 普通游玩永远不触发。启用后每 600 帧（约 10 秒）用 Graphics.snap_to_bitmap
# + get_pixel + Zlib 纯 Ruby 写一张 PNG 到本局 logs 目录（shot-XXX.png），
# 供 PC 端自动测试器拉回核对画面/字体/上屏，无需 fb0 / DRM master。
# 全程 begin/rescue 兜底：任何异常只禁用截图，绝不影响游戏本体。

begin
  require 'zlib'
  PATCH_DIR = File.dirname(File.expand_path(__FILE__))
  LOGS_DIR  = File.join(File.dirname(PATCH_DIR), 'logs')
  MARKER    = File.join(LOGS_DIR, '.autoshot')
  _marker   = File.exist?(MARKER)
  _snap     = defined?(Graphics.snap_to_bitmap) ? true : false
  AUTOSHOT_ENABLED = _marker && _snap
  if _marker
    # 自动测试排障：marker 存在却未启用时，把原因写进诊断文件
    begin
      File.binwrite(File.join(LOGS_DIR, '.autoshot-diag'),
                    "zlib=ok marker=#{_marker} snap=#{_snap} " \
                    "enabled=#{AUTOSHOT_ENABLED} ruby=#{RUBY_VERSION}\n")
    rescue Exception
    end
  end
rescue Exception => e
  AUTOSHOT_ENABLED = false
  begin
    File.binwrite('/tmp/pocketrm-autoshot-diag.txt',
                  "exception: #{e.class}: #{e.message}\n")
  rescue Exception
  end
end

if AUTOSHOT_ENABLED
  module PocketRMAutoShot
    SHOT_EVERY  = 600   # 每 600 帧（60fps ≈ 10s）一张
    MAX_SHOTS   = 20    # 上限 20 张（约 200s），防止长跑刷爆卡
    @frame = 0
    @count = 0
    @failed = false

    module_function

    def chunk(type, data)
      [data.bytesize].pack('N') + type + data + [Zlib.crc32(type + data)].pack('N')
    end

    def write_png(bmp, path)
      w = bmp.width
      h = bmp.height
      ihdr = [w, h, 8, 2, 0, 0, 0].pack('NNCCCCC')
      rows = []
      y = 0
      while y < h
        px = []
        x = 0
        while x < w
          c = bmp.get_pixel(x, y)
          px.push(c.red.to_i & 0xFF, c.green.to_i & 0xFF, c.blue.to_i & 0xFF)
          x += 1
        end
        rows.push("\x00".b + px.pack('C*'))
        y += 1
      end
      idat = Zlib::Deflate.deflate(rows.join)
      png = "\x89PNG\r\n\x1a\n".b + chunk('IHDR', ihdr) +
            chunk('IDAT', idat) + chunk('IEND', '')
      File.binwrite(path, png)
    end

    def maybe_shot
      return if @failed || @count >= MAX_SHOTS
      @frame += 1
      return unless @frame % SHOT_EVERY == 0
      bmp = Graphics.snap_to_bitmap
      begin
        @count += 1
        path = File.join(LOGS_DIR, format('shot-%03d.png', @count))
        write_png(bmp, path)
      rescue Exception => e
        @failed = true
        begin
          File.binwrite(File.join(LOGS_DIR, '.autoshot-diag'),
                        "shot failed: #{e.class}: #{e.message}\n")
        rescue Exception
        end
      end
    end
  end

  # 与 004/003 同款 alias 包装链（不用 prepend，防游戏脚本 alias 成递归环）。
  class << Graphics
    unless method_defined?(:pocketrm_autoshot_orig_update)
      alias pocketrm_autoshot_orig_update update
    end
    def update
      r = pocketrm_autoshot_orig_update
      begin
        PocketRMAutoShot.maybe_shot
      rescue Exception
        # 取证失败静默，不影响游戏
      end
      r
    end
  end
end
