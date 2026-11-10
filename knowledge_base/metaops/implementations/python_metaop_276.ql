/**
 * @name python_metaop_276
 * @description Generated final CodeQL for MetaOp: 获取字符串字面量的值
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_276
 */

import python

from StringLiteral s
select s, s.getText(), "String literal value/text."
