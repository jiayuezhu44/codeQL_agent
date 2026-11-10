/**
 * @name python_metaop_220
 * @description Generated final CodeQL for MetaOp: 获取增强赋值的右侧表达式
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_220
 */

import python

from AugAssign a
select a, a.getValue(), "Augmented assignment value."
