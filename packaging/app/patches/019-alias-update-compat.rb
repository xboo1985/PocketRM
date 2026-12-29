# encoding: utf-8
# PocketRM: RGSS1 missing-alias-target and Input.update recursion compatibility.
#
# Full 477-script static + load simulation of 魔力宝贝 found two more real
# blockers that were hidden behind the earlier Windows DLL abort:
#
# 1) Several 66RPG scripts alias `update` on classes that have no update
#    method in RGSS1 (XP has no Window#update / Scene_Base#update):
#      289:----打卡窗体----  class Scene_Rwch        alias var_66rpg_update update
#      390/403/406/410 完整鼠标系统  class Window_Selectable_gm  alias self_update update
#    MRI Ruby raises NameError "undefined method `update' for class ...".
#    Insert a harmless `def update; end unless method_defined?(:update)`
#    immediately before those aliases so the rest of each script loads intact.
#
# 2) 390/403/406/410 capture `@self_update = method('update')` and redefine
#    Input.update. 007-trgssx-text.rb prepends a module on Input.singleton_class,
#    so `method('update')` captures the prepended hook, whose `super` returns
#    to the newly redefined Input.update -> infinite recursion
#    (SystemStackError as soon as the main loop calls Input.update).
#    Capture `method('update').super_method` when a prepended hook exists,
#    keeping the 007 text-restore hook active without forming a cycle.

if defined?($RGSS_SCRIPTS) && $RGSS_SCRIPTS.is_a?(Array)
  scripts = 0
  aliases = 0
  captures = 0
  $RGSS_SCRIPTS.each do |entry|
    next unless entry.is_a?(Array) && entry.length > 3
    src = entry[3]
    next unless src.is_a?(String)
    orig_encoding = src.encoding
    bytes = src.dup.force_encoding(Encoding::ASCII_8BIT)
    next unless bytes.include?("alias self_update update".b) ||
                bytes.include?("alias var_66rpg_update update".b) ||
                bytes.include?("@self_update = method('update')".b)

    changed = false
    # Insert a no-op update before the alias if the class has none.
    bytes = bytes.gsub(/^([ \t]*)alias[ \t]+(self_update|var_66rpg_update)[ \t]+update[ \t]*(\r?\n)/) do
      indent, name, nl = $1, $2, $3
      changed = true
      aliases += 1
      "#{indent}def update; end unless method_defined?(:update)#{nl}#{indent}alias #{name} update#{nl}"
    end
    # Avoid capturing a prepended hook (007-trgssx-text) into a self-redefining wrapper.
    bytes = bytes.gsub(/@self_update[ \t]*=[ \t]*method\(['"]update['"]\)/) do
      changed = true
      captures += 1
      "@self_update = (method('update').super_method || method('update'))"
    end
    if changed
      entry[3] = bytes.force_encoding(orig_encoding)
      scripts += 1
    end
  end
  begin
    $stderr.puts("[PocketRM] alias/update compat: guarded #{aliases} alias(es), #{captures} Input.update capture(s) in #{scripts} script(s)")
    $stderr.flush
  rescue Exception
  end
end

# Break an Input.update recursion cycle caused by 007-trgssx-text.rb's
# `Input.singleton_class.prepend`. Game scripts use `alias` / `method(:update)`
# to wrap Input.update; those captures point at the prepended hook, whose
# `super` then re-enters the later wrapper -> SystemStackError in the main loop.
# Replace the hook body so it still restores Bitmap text once, but calls the
# original update Method directly instead of `super`.
if defined?(PocketRMTrgssxTextHook) && defined?(Input) &&
   Input.singleton_class.ancestors.include?(PocketRMTrgssxTextHook)
  begin
    base_update = Input.method(:update).super_method
    if base_update && defined?(PocketRMTrgssxText)
      PocketRMTrgssxTextHook.module_eval do
        define_method(:update) do |*args|
          unless @pocketrm_trgssx_text_done
            @pocketrm_trgssx_text_done = true
            PocketRMTrgssxText.restore_bitmap_text rescue nil
          end
          base_update.call(*args)
        end
      end
      begin
        $stderr.puts("[PocketRM] Input.update hook cycle broken (direct base call)")
        $stderr.flush
      rescue Exception
      end
    end
  rescue Exception => ex
    begin
      $stderr.puts("[PocketRM] Input.update hook guard error: #{ex.class}: #{ex.message}")
      $stderr.flush
    rescue Exception
    end
  end
end
