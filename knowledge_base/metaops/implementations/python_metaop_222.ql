/**
 * @name python_metaop_222_walrus
 * @description Generated final CodeQL for MetaOp: 获取 walrus 表达式的值
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_222_walrus
 */

import python

from AssignExpr a
select a, a.getValue(), "Walrus expression value."
