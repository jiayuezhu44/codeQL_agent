/**
 * @name python_metaop_293_dict
 * @description Generated final CodeQL for MetaOp: 获取 dict 字面量的一个值
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_293_dict
 */

import python

from Dict d, Expr v
where v = d.getAValue()
select d, v, "Dict value."
