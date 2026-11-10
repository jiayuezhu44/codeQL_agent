/**
 * @name python_metaop_264_break
 * @description Generated final CodeQL for MetaOp: 获取 break 语句
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_264_break
 */

import python

from Break b
select b, "Break statement."
