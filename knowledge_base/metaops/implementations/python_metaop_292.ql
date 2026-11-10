/**
 * @name python_metaop_292_dict
 * @description Generated final CodeQL for MetaOp: 获取 dict 字面量的一个键
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_292_dict
 */

import python

from Dict d, Expr k
where k = d.getAKey()
select d, k, "Dict key."
