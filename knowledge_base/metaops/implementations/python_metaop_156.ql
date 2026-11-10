/**
 * @name 检查变量是否遮蔽内置名称
 * @description 检查用户定义的变量赋值是否使用了 Python 内置名称。
 */

import python
import semmle.python.types.Builtins

from Variable v, Name store, Builtin builtin
where
  store = v.getAStore() and
  builtin = Builtin::builtin(v.getId())
select v, store, "Variable assignment shadows a Python builtin name."
