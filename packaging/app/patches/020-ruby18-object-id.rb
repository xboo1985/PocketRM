# encoding: utf-8
# PocketRM: Ruby 1.8 Object#id compatibility for RGSS1 scripts.
#
# Ruby 1.8 provided Object#id (a unique integer per object; nil.id == 4).
# Ruby 1.9 removed it in favor of Object#object_id. Many XP-era scripts call
# `.id` on values that may be nil (e.g. 272:人物跟随 setup: `actor.id <= 30`
# for empty party slots), which raises `undefined method 'id' for nil:NilClass`
# under mkxp-z's MRI Ruby 3.x. Restore the alias when the host lacks it.
# Classes that define their own `id` (Game_Actor, database objects, etc.) are
# unaffected: their method lookup wins over Object.

if RUBY_VERSION >= "1.9" && !Object.method_defined?(:id)
  class Object
    alias id object_id
  end
end
