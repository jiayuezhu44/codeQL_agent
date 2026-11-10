/**
 * @name python_metaop_113_keyword_only
 * @description Generated final CodeQL for MetaOp: 检查参数是否为 keyword-only 参数
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_113_keyword_only
 */

import python

from Function f, Name p
where p = f.getAKeywordOnlyArg()
select f, p, "Function has this keyword-only parameter."
