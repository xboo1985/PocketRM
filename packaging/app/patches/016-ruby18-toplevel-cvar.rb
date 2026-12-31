# encoding: utf-8
# PocketRM: Ruby 1.8 top-level `class << expr` class variable compatibility.
#
# Ruby 1.8 allowed `@@cvar` inside a top-level singleton class, e.g.
# 魔力宝贝 319:GIFSprite:613 `class << Graphics; @@gif_sprites = Array.new`.
# MRI Ruby 3.x raises RuntimeError "class variable access from toplevel"
# even when topSelf is not nil (verified on Ruby 3.0/3.1).
#
# Uses built-in RubyVM::AbstractSyntaxTree to rewrite ONLY :CVAR/:CVASGN nodes
# nested inside a :SCLASS that is itself outside class/module/def (i.e. a
# top-level singleton class). Normal class variables inside class/module are
# untouched. Rewrites them to $pocketrm_cvar_<name> on ASCII-8BIT bytes so
# GBK/Shift_JIS bytes stay byte-for-byte identical.
#
# Optimization: 015 performs this AST pass together with its own nil-self pass
# and sets $POCKETRM_AST_CVAR_DONE; when present this standalone pass is a
# no-op. If 015 is disabled, this file still works independently with a byte
# pre-filter (only 12/477 scripts contain both `@@` and `class`).

if !defined?($POCKETRM_AST_CVAR_DONE) &&
   defined?($RGSS_SCRIPTS) && $RGSS_SCRIPTS.is_a?(Array) &&
   defined?(RubyVM::AbstractSyntaxTree) &&
   RubyVM::AbstractSyntaxTree.respond_to?(:parse)
  begin
    module PocketRmTopCvar
      SCOPE_NODES = %i[CLASS MODULE DEFN DEFS].freeze
      CVAR_NODES = %i[CVAR CVASGN].freeze

      module_function

      def collect(node, in_scope, in_top_sclass, edits)
        case node
        when Array
          node.each { |child| collect(child, in_scope, in_top_sclass, edits) }
          return
        end
        return unless node.is_a?(RubyVM::AbstractSyntaxTree::Node)

        if CVAR_NODES.include?(node.type) && in_top_sclass
          name = node.children[0].to_s
          if name.start_with?("@@")
            edits[node.first_lineno] << [
              node.first_column, name.bytesize,
              "$pocketrm_cvar_#{name[2..-1]}"
            ]
          end
        end
        child_scope = in_scope || SCOPE_NODES.include?(node.type)
        child_top_sc = in_top_sclass || (node.type == :SCLASS && !in_scope)
        node.children.each do |child|
          collect(child, child_scope, child_top_sc, edits)
        end
      end

      def rewrite(source)
        raw = source.to_s.dup
        orig_encoding = raw.encoding
        bytes = raw.dup.force_encoding(Encoding::ASCII_8BIT)
        return [source, 0] unless bytes.include?("@@".b) && bytes.include?("class".b)

        old_verbose = $VERBOSE
        begin
          $VERBOSE = nil
          root = RubyVM::AbstractSyntaxTree.parse(bytes)
        ensure
          $VERBOSE = old_verbose
        end
        edits = Hash.new { |h, k| h[k] = [] }
        collect(root, false, false, edits)
        return [source, 0] if edits.empty?

        out = bytes.lines
        changed = 0
        edits.each do |line, line_edits|
          text = out[line - 1]
          next unless text
          line_edits.sort_by { |col,| -col }.each do |col, len, rep|
            next unless text[col, len] == "@@" + rep[15..-1]
            text[col, len] = rep
            changed += 1
          end
        end
        [out.join.force_encoding(orig_encoding), changed]
      end
    end

    scripts = 0
    changed = 0
    skipped = 0
    $RGSS_SCRIPTS.each do |entry|
      next unless entry.is_a?(Array) && entry.length > 3
      src = entry[3]
      next unless src.is_a?(String)
      begin
        new_src, n = PocketRmTopCvar.rewrite(src)
        if n > 0
          entry[3] = new_src
          scripts += 1
          changed += n
        end
      rescue Exception
        skipped += 1
      end
    end
    begin
      $stderr.puts("[PocketRM] Ruby 1.8 top-level cvar compat (AST): rewrote #{changed} cvar(s) in #{scripts} script(s), skipped #{skipped}")
      $stderr.flush
    rescue Exception
    end
  rescue Exception => ex
    begin
      $stderr.puts("[PocketRM] Ruby 1.8 top-level cvar compat error: #{ex.class}: #{ex.message}")
      $stderr.flush
    rescue Exception
    end
  end
end
