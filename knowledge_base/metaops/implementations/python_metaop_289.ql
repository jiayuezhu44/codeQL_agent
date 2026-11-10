/**
 * @name python_metaop_289_list
 * @description Generated final CodeQL for MetaOp: 获取 list 字面量的一个元素
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_289_list
 */

import python

from List l, Expr e
where e = l.getAnElt()
select l, e, "List element."
