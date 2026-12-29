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

if ENV["POCKETRM_RGSS1_NIL_SELF"] == "1" && nil.frozen? &&
   defined?($RGSS_SCRIPTS) && $RGSS_SCRIPTS.is_a?(Array)
  begin
    if defined?(RubyVM::AbstractSyntaxTree) &&
       RubyVM::AbstractSyntaxTree.respond_to?(:parse)
      module PocketRmTopIvar
        SCOPE_NODES = %i[CLASS MODULE DEFN DEFS SCLASS].freeze
        IVAR_NODES = %i[IVAR IASGN].freeze

        module_function

        def collect(node, in_scope, edits)
          case node
          when Array
            node.each { |child| collect(child, in_scope, edits) }
            return
          end
          return unless node.is_a?(RubyVM::AbstractSyntaxTree::Node)

          if IVAR_NODES.include?(node.type) && !in_scope
            name = node.children[0].to_s
            if name.start_with?("@") && !name.start_with?("@@")
              edits[node.first_lineno] << [
                node.first_column, name.bytesize,
                "$pocketrm_top_#{name[1..-1]}"
              ]
            end
          end
          child_scope = in_scope || SCOPE_NODES.include?(node.type)
          node.children.each { |child| collect(child, child_scope, edits) }
        end

        def rewrite(source)
          raw = source.to_s.dup
          orig_encoding = raw.encoding
          bytes = raw.dup.force_encoding(Encoding::ASCII_8BIT)
          old_verbose = $VERBOSE
          begin
            $VERBOSE = nil
            root = RubyVM::AbstractSyntaxTree.parse(bytes)
          ensure
            $VERBOSE = old_verbose
          end
          edits = Hash.new { |h, k| h[k] = [] }
          collect(root, false, edits)
          return [source, 0] if edits.empty?

          out = bytes.lines
          changed = 0
          edits.each do |line, line_edits|
            text = out[line - 1]
            next unless text
            line_edits.sort_by { |col,| -col }.each do |col, len, rep|
              # "$pocketrm_top_" is 14 ASCII bytes; verify exact byte match first
              next unless text[col, len] == "@" + rep[14..-1]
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
          new_src, n = PocketRmTopIvar.rewrite(src)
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
        $stderr.puts("[PocketRM] RGSS1 nil-self compat (AST): rewrote #{changed} ivar(s) in #{scripts} script(s), skipped #{skipped}")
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
