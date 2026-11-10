/**
 * @name python_metaop_174
 * @description Generated final CodeQL for MetaOp: 获取下标访问的对象
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_174
 */

import python

from Subscript s
select s, s.getObject(), "Subscript receiver object."
