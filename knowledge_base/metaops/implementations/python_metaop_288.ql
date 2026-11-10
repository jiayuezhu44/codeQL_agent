/**
 * @name python_metaop_288_none
 * @description Generated final CodeQL for MetaOp: 检查字面量是否为 None
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_288_none
 */

import python

from None n
select n, "None literal."
