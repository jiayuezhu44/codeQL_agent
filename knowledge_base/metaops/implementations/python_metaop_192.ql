/**
 * @name python_metaop_192
 * @description Generated final CodeQL for MetaOp: 获取调用所在模块
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_192
 */

import python

from Call call
select call, call.getEnclosingModule(), "Call is inside this module."
