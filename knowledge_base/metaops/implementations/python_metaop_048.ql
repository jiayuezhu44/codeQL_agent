/**
 * @name python_metaop_048_enum
 * @description Generated final CodeQL for MetaOp: 检查类是否为 enum 类
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_048_enum
 */

import python

from Class c, Expr base
where
  base = c.getABase() and
  (base.toString() = "Enum" or base.toString().matches("%.Enum") or base.toString().matches("%IntEnum%") or base.toString().matches("%StrEnum%"))
select c, base, "Class inherits from an enum base."
