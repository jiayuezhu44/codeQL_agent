/**
 * @name python_metaop_294
 * @description Generated final CodeQL for MetaOp: 检查集合字面量是否为空
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_294
 */

import python

from Expr c
where (c instanceof List or c instanceof Tuple or c instanceof Set or c instanceof Dict) and not exists(Expr e | e = c.getASubExpression())
select c, "Collection literal is empty."
