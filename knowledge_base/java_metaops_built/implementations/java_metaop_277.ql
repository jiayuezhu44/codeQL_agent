/**
 * @id java_metaop_277
 * @kind problem
 * @problem.severity recommendation
 */
import java

from AssignExpr assignment, VarRead right
where right = assignment.getRightOperand() and right.toString() = "b"
select right, "Right operand of assignment: " + assignment.toString()
