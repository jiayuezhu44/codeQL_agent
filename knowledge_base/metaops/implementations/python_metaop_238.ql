/**
 * @name python_metaop_238_lambda
 * @description Generated final CodeQL for MetaOp: 获取 lambda 表达式参数
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_238_lambda
 */

import python

from Lambda l
select l, l.getArgs(), "Lambda parameters."
