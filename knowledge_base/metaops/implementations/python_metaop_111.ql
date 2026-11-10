/**
 * @name python_metaop_111
 * @description Generated final CodeQL for MetaOp: 检查参数默认值是否为可变对象
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_111
 */

import python

from Parameter p, Expr d
where d = p.getDefault() and (d instanceof List or d instanceof Dict or d instanceof Set)
select p, d, "Parameter default is a mutable literal."
