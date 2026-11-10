/**
 * @name python_metaop_279_f_string
 * @description Generated final CodeQL for MetaOp: 检查字符串字面量是否为 f-string
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_279_f_string
 */

import python

from Fstring f
select f, "Expression is an f-string."
