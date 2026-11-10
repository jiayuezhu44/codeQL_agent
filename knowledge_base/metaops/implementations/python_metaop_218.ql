/**
 * @name python_metaop_218
 * @description Generated final CodeQL for MetaOp: 获取增强赋值的目标
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_218
 */

import python

from AugAssign a
select a, a.getTarget(), "Augmented assignment target."
