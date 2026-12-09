/**
 * @name Get the left operand of an assignment expression
 * @description Reports the left-side reference `a` of a simple assignment expression.
 * @kind problem
 * @problem.severity recommendation
 * @id java/metaop-276
 */

import java

from AssignExpr assignment, VarWrite destination
where destination = assignment.getDest() and destination.toString() = "a"
select destination, "Assignment left operand."
