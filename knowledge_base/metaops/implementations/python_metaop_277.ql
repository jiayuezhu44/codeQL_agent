/**
 * @name python_metaop_277
 * @description Generated final CodeQL for MetaOp: 获取字符串字面量长度
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_277
 */

import python

from StringLiteral s
select s, s.getText().length(), "String literal text length."
