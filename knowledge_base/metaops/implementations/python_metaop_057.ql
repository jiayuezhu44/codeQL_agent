/**
 * @name python_metaop_057_mro
 * @description Generated final CodeQL for MetaOp: 获取类的 MRO 中的一个父类
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_057_mro
 */

import python

from Class c, Expr base
where base = c.getABase()
select c, base, "Class has this base expression as an MRO-related parent candidate."
