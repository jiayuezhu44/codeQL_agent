/**
 * @name python_metaop_284_complex
 * @description Generated final CodeQL for MetaOp: 检查数字字面量是否为 complex
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_284_complex
 */

import python

from ImaginaryLiteral n
select n, n.getValue(), "Complex/imaginary literal value."
