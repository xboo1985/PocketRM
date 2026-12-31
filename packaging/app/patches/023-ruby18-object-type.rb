# encoding: utf-8
# PocketRM: Ruby 1.8 Object#type compatibility for RGSS1 scripts.
#
# Ruby 1.8 provided Object#type as an alias of Object#class; Ruby 1.9 removed
# it. XP-era scripts rely on `nil.type` returning NilClass as a no-op guard.
# For example 272:人物跟随:370 `case @move_list[i].type` when @characters[i]
# exists but the corresponding move-list slot is still nil; after ~16 minutes
# of walking this raises `undefined method 'type' for nil:NilClass` under
# mkxp-z's MRI Ruby 3.x and kills the game with exit code 1.
# Restore the alias only when the host lacks it. Classes defining their own
# `type` / `type=` (RPG::Weather, etc.) keep precedence over Object.
#
# All 13 `.type` call sites across the 477 scripts of this game were audited;
# restoring Object#type matches the original Ruby 1.8 semantics.

if RUBY_VERSION >= "1.9" && !Object.method_defined?(:type)
  class Object
    alias type class
  end
end
