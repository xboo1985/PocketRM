# encoding: utf-8
# PocketRM: automatic bundled font family alias resolver.
# Many PC RPG Maker games ship custom pixel fonts in ./Fonts/ and refer to them
# by file name or a localized label in Font.default_name / Font.new, while
# mkxp-z's FontManager indexes fonts by TTF family name (nameID=1 / FreeType
# face family, case-insensitive) and only loads .ttf/.otf (not .ttc).
#
# This patch scans ./Fonts/ once (reading only SFNT directory + 'name' table),
# and ONLY rewrites a requested font name when Font.exist?(name) is false
# (i.e. mkxp-z cannot find the original name anyway). Already-working names
# are never touched.

module PocketRMFontAutoMap
  module_function

  FONT_EXTS = [".ttf", ".otf"].freeze

  def find_fonts_dir
    @fonts_dir_checked ||= false
    return @fonts_dir if defined?(@fonts_dir) && @fonts_dir_checked
    @fonts_dir_checked = true
    @fonts_dir = nil
    begin
      dir = Dir.pwd
      Dir.foreach(dir) do |entry|
        e = entry.downcase
        if e == "fonts"
          p = File.join(dir, entry)
          @fonts_dir = p if File.directory?(p)
          break
        end
      end
    rescue Exception
      @fonts_dir = nil
    end
    @fonts_dir
  end

  def normalize_key(str)
    s = str.to_s.downcase
    s = s.gsub(/[\s\-_\.\(\)\[\]（）]/, "")
    s
  end

  def decode_sfnt_str(raw, platform_id, encoding_id)
    return nil if raw.nil? || raw.empty?
    s = raw.dup
    begin
      if platform_id == 0 || (platform_id == 3 && (encoding_id == 1 || encoding_id == 10))
        s = s.force_encoding("UTF-16BE").encode("UTF-8", :invalid => :replace, :undef => :replace, :replace => "")
      elsif platform_id == 1
        s = s.force_encoding("macRoman").encode("UTF-8", :invalid => :replace, :undef => :replace, :replace => "")
      else
        s.force_encoding("UTF-8")
        s = s.scrub("") unless s.valid_encoding?
      end
    rescue Exception
      s = s.gsub("\x00", "")
      s.force_encoding("UTF-8")
    end
    s = s.gsub(/\x00/, "").strip
    s.empty? ? nil : s
  end

  # Parse SFNT 'name' table from a single font file without loading whole file.
  def read_font_names(path)
    names = []
    File.open(path, "rb") do |f|
      tag = f.read(4)
      if tag == "ttcf"
        # TrueType Collection: parse first face only for reference (mkxp-z skips ttc)
        hdr = f.read(8)
        return names if hdr.nil? || hdr.bytesize < 8
        off = hdr[4, 4].unpack("N")[0]
        f.seek(off)
      end
      # After tag (4 bytes) or TTC face seek, next 2 bytes are numTables (SFNT offset 4)
      nt_raw = f.read(2)
      return names if nt_raw.nil? || nt_raw.bytesize < 2
      num_tables = nt_raw.unpack("n")[0]
      f.seek(12)
      table_off = nil
      table_len = 0
      num_tables.times do
        rec = f.read(16)
        break if rec.nil? || rec.bytesize < 16
        ttag, _csum, toff, tlen = rec.unpack("a4NNN")
        if ttag == "name"
          table_off = toff
          table_len = tlen
          break
        end
      end
      return names if table_off.nil? || table_len.to_i < 6

      f.seek(table_off)
      nh = f.read(6)
      return names if nh.nil? || nh.bytesize < 6
      _fmt, count, str_off = nh.unpack("nnn")
      storage_base = table_off + str_off
      count.times do
        rec = f.read(12)
        break if rec.nil? || rec.bytesize < 12
        pid, eid, lid, nid, ln, off = rec.unpack("nnnnnn")
        pos = f.pos
        f.seek(storage_base + off)
        raw = f.read(ln)
        f.seek(pos)
        s = decode_sfnt_str(raw, pid, eid)
        next unless s
        names << [nid, pid, eid, lid, s]
      end
    end
    names
  rescue Exception
    []
  end

  # Preferred canonical family (nameID=1) guaranteed to be indexed by mkxp-z.
  def canonical_family_from_records(recs)
    fam1 = recs.select { |r| r[0] == 1 }.map { |r| r[4] }
    return nil if fam1.empty?
    us = recs.find { |r| r[0] == 1 && r[1] == 3 && (r[3] == 0x0409 || r[2] == 1) && !r[4].empty? }
    return us[4] if us
    return fam1.first
  end

  def build_aliases
    aliases = {}
    norm_aliases = {}
    fdir = find_fonts_dir
    return [aliases, norm_aliases] if fdir.nil?

    begin
      Dir.foreach(fdir) do |entry|
        next if entry == "." || entry == ".."
        ext = File.extname(entry).downcase
        next unless FONT_EXTS.include?(ext)
        path = File.join(fdir, entry)
        next unless File.file?(path)

        recs = read_font_names(path)
        next if recs.empty?
        canonical = canonical_family_from_records(recs)
        next if canonical.nil? || canonical.empty?

        stem = File.basename(entry)[0...-ext.length]
        cand_strings = [stem, canonical]
        recs.each do |r|
          # nameID: 1 family, 3 unique id, 4 full name, 6 postscript, 16 preferred family
          cand_strings << r[4] if [1, 4, 6, 16].include?(r[0])
        end
        cand_strings.each do |s|
          next if s.nil? || s.empty?
          # First file wins for shared family labels, exact stem always mapped
          aliases[s] ||= canonical if s != canonical
          nk = normalize_key(s)
          norm_aliases[nk] ||= canonical unless nk.empty? || s == canonical
        end
        # Exact filename stem mapping has high priority
        aliases[stem] = canonical
        norm_aliases[normalize_key(stem)] = canonical
      end
    rescue Exception => e
      $stderr.puts("[PocketRM] font auto-map scan error: #{e.class}: #{e}")
    end

    [aliases, norm_aliases]
  end

  def tables
    @tables ||= build_aliases
  end

  def font_exists?(name)
    $pocketrm_orig_font_exist.call(name)
  rescue Exception
    false
  end

  def resolve_single(name)
    return name unless name.is_a?(String)
    return name if name.empty?
    return name if font_exists?(name)

    a, na = tables
    target = a[name] || na[normalize_key(name)]
    if target && target != name && font_exists?(target)
      unless @logged_map
        @logged_map = {}
      end
      unless @logged_map[name]
        @logged_map[name] = true
        $stderr.puts("[PocketRM] font alias: #{name} -> #{target}")
        $stderr.flush
      end
      return target
    end
    name
  end

  def resolve(name)
    if name.is_a?(Array)
      return name.map { |n| resolve_single(n) }
    end
    resolve_single(name)
  end
end

begin
  $pocketrm_orig_font_exist = Font.method(:exist?)

  module PocketRMFontAutoClassHook
    def default_name=(name)
      super(PocketRMFontAutoMap.resolve(name))
    end

    def exist?(name)
      return true if super(name)
      r = PocketRMFontAutoMap.resolve(name)
      r != name ? super(r) : false
    end
  end

  module PocketRMFontAutoInstHook
    def initialize(*args, &blk)
      if args.length > 0 && (args[0].is_a?(String) || args[0].is_a?(Array))
        args[0] = PocketRMFontAutoMap.resolve(args[0])
      end
      super(*args, &blk)
    end

    def name=(name)
      super(PocketRMFontAutoMap.resolve(name))
    end
  end

  Font.singleton_class.prepend(PocketRMFontAutoClassHook) unless
    Font.singleton_class.ancestors.include?(PocketRMFontAutoClassHook)
  Font.prepend(PocketRMFontAutoInstHook) unless
    Font.ancestors.include?(PocketRMFontAutoInstHook)

  $stderr.puts("[PocketRM] font auto-map hook ready")
  $stderr.flush
rescue Exception => e
  $stderr.puts("[PocketRM] 009-font-auto-map load error: #{e.class}: #{e}")
  $stderr.flush
end
