# encoding: utf-8
# PocketRM: Ruby 1.8 Thread.critical compatibility.
#
# Ruby 1.8 had Thread.critical / Thread.critical= for manual GVL locking;
# MRI Ruby 1.9+ removed both (GVL handles scheduling internally). 魔力宝贝
# 319:GIFSprite:621/623 calls `Thread.critical = true/false` inside
# `Graphics.update_critical`, which raises NoMethodError on Ruby 3.x.
# Provide a no-op shim only when Thread.critical= is missing.

unless Thread.respond_to?(:critical=)
  class << Thread
    def critical=(_flag)
    end

    def critical
      false
    end
  end
  begin
    $stderr.puts("[PocketRM] Ruby 1.8 Thread.critical compat: no-op shim installed")
    $stderr.flush
  rescue Exception
  end
end
