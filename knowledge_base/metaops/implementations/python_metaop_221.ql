/**
 * @name python_metaop_221_walrus
 * @description Generated final CodeQL for MetaOp: 获取 walrus 表达式的目标
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_221_walrus
 */

import python

from AssignExpr a
select a, a.getTarget(), "Walrus expression target."
