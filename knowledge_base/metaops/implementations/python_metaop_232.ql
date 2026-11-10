/**
 * @name python_metaop_232_x
 * @description Finds comparisons that use the specified comparison operator.
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_232_x
 */

import python

from Compare comparison, Cmpop op
where
  comparison.getAnOp() = op and
  // C1: Replace the placeholder with a source operator symbol such as "<".
  op.getSymbol() = "<TARGET_COMPARISON_OPERATOR>"
select comparison, op.getSymbol(), "Comparison uses the specified operator."
