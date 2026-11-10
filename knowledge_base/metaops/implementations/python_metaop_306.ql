/**
 * @name python_metaop_306_decorator
 * @description Generated final CodeQL for MetaOp: 获取函数的 decorator
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_306_decorator
 */

import python

from Function f, Expr decorator
where decorator = f.getADecorator()
select f, decorator, "Function decorator."
