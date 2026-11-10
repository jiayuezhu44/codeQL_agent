/**
 * @name python_metaop_331_try_except
 * @description Generated final CodeQL for MetaOp: 获取 try 语句的一个 except 分支
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_331_try_except
 */

import python

from Try t, ExceptionHandler h
where h = t.getAHandler()
select t, h, "Try exception handler."
