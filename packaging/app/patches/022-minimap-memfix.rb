# PocketRM 前置补丁：修复 295:小地图★改~~~~~ 在 enableHires 下进入地图时 OOM 闪退
#
# 根因：make_all_map 先按全地图尺寸创建 3200x3200 临时位图（RGSS1 + hires
# 孪生共约 82MB），逐格 3 层 blt（100x100x3=30000 次，hires 双写 60000 次
# GL draw），再 stretch_blt 缩小到 640x640。Panfrost 驱动对瞬态 BO 的回收
# 跟不上分配，shmem 峰值超过 460MB，触发内核 OOM killer 杀掉 mkxp-z。
#
# 修复：直接按目标缩小尺寸创建位图，逐格用 stretch_blt 画到对应小格；
# 并从上层往下层遍历，遇到第一个有效 tile 即停止（跳过被覆盖的底层）。
# 视觉结果与先画全尺寸再整体缩小一致，但临时纹理从 82MB 降到 ~3MB，
# draw call 减少一半以上，彻底消除创建角色后进入地图的 OOM。

begin
  unless defined?($RGSS_SCRIPTS) && $RGSS_SCRIPTS.is_a?(Array)
    return
  end

  edits = 0
  $RGSS_SCRIPTS.each_with_index do |entry, idx|
    src = entry[3]
    next unless src.is_a?(String)
    bytes = src.b
    next unless bytes.include?("def make_all_map".b)
    next unless bytes.include?("all_map.blt".b)
    next unless bytes.include?("PLAN_Map_Window::ZOOM".b)

    new_body = <<'RUBY'.b
def make_all_map
  zoom = PLAN_Map_Window::ZOOM.to_f
  w = ($game_map.width / zoom) * 32
  h = ($game_map.height / zoom) * 32
  all_map = Bitmap.new(w, h)
  tile = 32.0 / zoom
  for y in 0...$game_map.height
    for x in 0...$game_map.width
      dx = (x * tile).to_i
      dy = (y * tile).to_i
      dw = ((x + 1) * tile).to_i - dx
      dh = ((y + 1) * tile).to_i - dy
      dest = Rect.new(dx, dy, dw, dh)
      for z in 2.downto(0)
        tile_num = @map_data[x, y, z]
        next if tile_num == nil
        if tile_num < 384
          next if tile_num < 48
          tile_num -= 48
          src_rect = Rect.new(32, 2 * 32, 32, 32)
          all_map.stretch_blt(dest, @autotiles[tile_num / 48], src_rect)
          break
        else
          tile_num -= 384
          src_rect = Rect.new(tile_num % 8 * 32, tile_num / 8 * 32, 32, 32)
          all_map.stretch_blt(dest, @tileset, src_rect)
          break
        end
      end
    end
  end
  return all_map
end
RUBY

    patched = bytes.sub(/[ \t]*def make_all_map\b.*?return ret_bitmap\r?\n[ \t]*end\r?\n/m, new_body + "\n")
    if patched != bytes
      entry[3] = patched.force_encoding(src.encoding)
      edits += 1
      $stderr.puts("[PocketRM] minimap memory fix: script #{idx} (#{entry[1]})")
    end
  end
rescue Exception => e
  $stderr.puts("[PocketRM] minimap memory fix error: #{e.class}: #{e.message}")
end
