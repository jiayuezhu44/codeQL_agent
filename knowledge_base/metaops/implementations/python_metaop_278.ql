/**
 * @name python_metaop_278
 * @description Generated final CodeQL for MetaOp: 检查字符串字面量是否为空
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_278
 */

import python

from StringLiteral s
where s.getText() = "" or s.getText() = "''" or s.getText() = "\"\""
select s, "String literal is empty."
