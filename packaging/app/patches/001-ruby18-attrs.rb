# PocketRM 前置补丁：老 Ruby（1.8 / RGSS）写法兼容
#
# attr_accessor :$book1 这类写法在 Ruby 1.8 里不报错，Ruby 3.1 会抛
#   NameError: invalid attribute name '$book1'
# 于是游戏在脚本加载阶段（如 黑暗圣剑传说 的 002:Game_Temp:58）直接退出。
# 这里把 "$" 开头的属性名直接忽略（它们本来也不可能是合法方法名，
# 原游戏实际用的是同名全局变量），其它属性名照常定义。
#
# 这个文件通过 mkxp.json 的 preloadScript 在游戏脚本之前执行，不要改名。

class Module
  unless method_defined?(:pocketrm_attr_accessor_orig)
    alias_method :pocketrm_attr_accessor_orig, :attr_accessor
    alias_method :pocketrm_attr_reader_orig, :attr_reader
    alias_method :pocketrm_attr_writer_orig, :attr_writer
  end

  def pocketrm_filter_attrs(names)
    bad, good = names.partition { |n| n.to_s.start_with?("$") }
    unless bad.empty?
      begin
        $stderr.puts("PocketRM: 忽略非法属性名 #{bad.inspect}")
      rescue Exception
      end
    end
    good
  end

  def attr_accessor(*names)
    good = pocketrm_filter_attrs(names)
    pocketrm_attr_accessor_orig(*good) unless good.empty?
    nil
  end

  def attr_reader(*names)
    good = pocketrm_filter_attrs(names)
    pocketrm_attr_reader_orig(*good) unless good.empty?
    nil
  end

  def attr_writer(*names)
    good = pocketrm_filter_attrs(names)
    pocketrm_attr_writer_orig(*good) unless good.empty?
    nil
  end
end