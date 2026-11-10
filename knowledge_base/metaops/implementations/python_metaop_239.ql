/**
 * @name python_metaop_239_lambda
 * @description Generated final CodeQL for MetaOp: 获取 lambda 表达式主体
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_239_lambda
 */

import python

from Lambda l
select l, l.getExpression(), "Lambda body expression."
