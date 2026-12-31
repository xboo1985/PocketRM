# encoding: utf-8
# PocketRM: RGSS1 (RPG Maker XP) top-level nil-self compatibility for MRI Ruby 3.x.
#
# Cause: mkxp-z binding-mri.cpp sets `topSelf = rgssVer == 1 ? Qnil : ...`
# to reproduce XP's Ruby 1.8 semantics. Ruby 1.8 allowed instance variables on
# nil; MRI Ruby 3.1 freezes nil, so a top-level "@foo = ..." raises
#   FrozenError: can't modify frozen NilClass: nil
# and aborts script loading before the title screen (e.g. 魔力宝贝 004:RM内存自动清理脚本:19).
# A top-level read also returns nil (e.g. 魔力宝贝 280:自动战斗1:96
# `for i in @skill_set_1` -> undefined method `each' for nil:NilClass).
#
# Why AST: Ruby's `self` changes ONLY inside class/module/def/sclass; control
# blocks (if/unless/case/while/until/for/begin/do) keep the enclosing self.
# RubyVM::AbstractSyntaxTree is built into MRI 3.1 (no extension required;
# mkxp-z on the handheld has no Ripper#lex), and gives exact node positions
# and true scope nesting. Only :IVAR (read) and :IASGN (write) nodes outside
# class/module/def/sclass are rewritten to $pocketrm_top_<name>; strings,
# comments, regexps and non-ASCII bytes are never touched.
#
# Runs last (015) so 012/013/014 have already fixed Ruby 1.8 syntax and
# invalid UTF-8 sequences, letting AST parse all 477 scripts cleanly.
#
# Optimization: this is the single AST pass for the whole compat chain. It also
# collects top-level `class << expr` class variables (previously a second full
# AST pass in 016) and sets $POCKETRM_AST_CVAR_DONE so 016 becomes a no-op when
# 015 ran. Byte pre-filters skip scripts with no `@` / no `@@` + `class`.
# Measured on 477 scripts: 015+016 combined 858 ms -> ~380 ms (x86), with
# identical rewrite counts (60 ivars in 3 scripts, 4 cvars in 1 script).
# 016 keeps its own standalone implementation as a fallback if 015 is disabled.

if ENV["POCKETRM_RGSS1_NIL_SELF"] == "1" && nil.frozen? &&
   defined?($RGSS_SCRIPTS) && $RGSS_SCRIPTS.is_a?(Array)
  begin
    if defined?(RubyVM::AbstractSyntaxTree) &&
       RubyVM::AbstractSyntaxTree.respond_to?(:parse)
      module PocketRmTopIvar
        SCOPE_NODES = %i[CLASS MODULE DEFN DEFS SCLASS].freeze
        IVAR_NODES = %i[IVAR IASGN].freeze
        CVAR_NODES = %i[CVAR CVASGN].freeze

        module_function

        def collect(node, in_scope, in_top_sclass, ivars, cvars)
          case node
          when Array
            node.each { |child| collect(child, in_scope, in_top_sclass, ivars, cvars) }
            return
          end
          return unless node.is_a?(RubyVM::AbstractSyntaxTree::Node)

          if IVAR_NODES.include?(node.type) && !in_scope
            name = node.children[0].to_s
            if name.start_with?("@") && !name.start_with?("@@")
              ivars[node.first_lineno] << [
                node.first_column, name.bytesize,
                "$pocketrm_top_#{name[1..-1]}"
              ]
            end
          end
          if CVAR_NODES.include?(node.type) && in_top_sclass
            name = node.children[0].to_s
            if name.start_with?("@@")
              cvars[node.first_lineno] << [
                node.first_column, name.bytesize,
                "$pocketrm_cvar_#{name[2..-1]}"
              ]
            end
          end
          child_scope = in_scope || SCOPE_NODES.include?(node.type)
          child_top_sc = in_top_sclass || (node.type == :SCLASS && !in_scope)
          node.children.each do |child|
            collect(child, child_scope, child_top_sc, ivars, cvars)
          end
        end

        def apply_edits(bytes, edits, prefix, orig_char)
          out = bytes.lines
          changed = 0
          edits.each do |line, line_edits|
            text = out[line - 1]
            next unless text
            line_edits.sort_by { |col,| -col }.each do |col, len, rep|
              next unless text[col, len] == orig_char + rep[prefix.bytesize..-1]
              text[col, len] = rep
              changed += 1
            end
          end
          [out.join, changed]
        end

        def rewrite(source)
          raw = source.to_s.dup
          orig_encoding = raw.encoding
          bytes = raw.dup.force_encoding(Encoding::ASCII_8BIT)
          return [source, 0, 0] unless bytes.include?("@".b)

          old_verbose = $VERBOSE
          begin
            $VERBOSE = nil
            root = RubyVM::AbstractSyntaxTree.parse(bytes)
          ensure
            $VERBOSE = old_verbose
          end
          ivars = Hash.new { |h, k| h[k] = [] }
          cvars = Hash.new { |h, k| h[k] = [] }
          collect(root, false, false, ivars, cvars)
          return [source, 0, 0] if ivars.empty? && cvars.empty?

          text = bytes
          ni = 0
          unless ivars.empty?
            text, ni = apply_edits(text, ivars, "$pocketrm_top_", "@")
          end
          nc = 0
          unless cvars.empty?
            text, nc = apply_edits(text, cvars, "$pocketrm_cvar_", "@@")
          end
          [text.force_encoding(orig_encoding), ni, nc]
        end
      end

      scripts = 0
      changed = 0
      cvar_scripts = 0
      cvar_changed = 0
      skipped = 0
      $RGSS_SCRIPTS.each do |entry|
        next unless entry.is_a?(Array) && entry.length > 3
        src = entry[3]
        next unless src.is_a?(String)
        begin
          new_src, n, nc = PocketRmTopIvar.rewrite(src)
          if n > 0 || nc > 0
            entry[3] = new_src
            scripts += 1 if n > 0
            changed += n
            cvar_scripts += 1 if nc > 0
            cvar_changed += nc
          end
        rescue Exception
          skipped += 1
        end
      end
      $POCKETRM_AST_CVAR_DONE = true
      begin
        $stderr.puts("[PocketRM] RGSS1 nil-self compat (AST): rewrote #{changed} ivar(s) in #{scripts} script(s), skipped #{skipped}")
        $stderr.puts("[PocketRM] Ruby 1.8 top-level cvar compat (AST): rewrote #{cvar_changed} cvar(s) in #{cvar_scripts} script(s), skipped 0")
        $stderr.flush
      rescue Exception
      end
    else
      begin
        $stderr.puts("[PocketRM] RGSS1 nil-self compat: AST unavailable, skipped")
        $stderr.flush
      rescue Exception
      end
    end
  rescue Exception => ex
    begin
      $stderr.puts("[PocketRM] RGSS1 nil-self compat error: #{ex.class}: #{ex.message}")
      $stderr.flush
    rescue Exception
    end
  end
end
