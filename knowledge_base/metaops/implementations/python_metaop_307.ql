/**
 * @name python_metaop_307_decorator
 * @description Generated final CodeQL for MetaOp: 获取类的 decorator
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_307_decorator
 */

import python

from Class c, Expr decorator
where decorator = c.getADecorator()
select c, decorator, "Class decorator."
