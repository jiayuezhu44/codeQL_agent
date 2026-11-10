/**
 * @name python_metaop_290_tuple
 * @description Generated final CodeQL for MetaOp: 获取 tuple 字面量的一个元素
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_290_tuple
 */

import python

from Tuple tupleLiteral, Expr element
where element = tupleLiteral.getASubExpression()
select tupleLiteral, element, "Tuple element."
