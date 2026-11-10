/**
 * @name python_metaop_280_f_string
 * @description Generated final CodeQL for MetaOp: 获取 f-string 中的插值表达式
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_280_f_string
 */

import python

from Fstring f, FormattedValue v
where f.contains(v)
select f, v, "F-string interpolation expression."
