/**
 * @name python_metaop_265_continue
 * @description Generated final CodeQL for MetaOp: 获取 continue 语句
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_265_continue
 */

import python

from Continue c
select c, "Continue statement."
