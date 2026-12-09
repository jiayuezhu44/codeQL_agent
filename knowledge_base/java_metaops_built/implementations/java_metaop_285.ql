/**
 * @name Get operand of unary minus expression
 * @description Selects the direct operand reference named a of a unary minus expression.
 * @kind problem
 * @problem.severity recommendation
 * @id java/unary-minus-operand
 */
import java

from MinusExpr minus, VarRead operand
where minus.getOperand() = operand and operand.getVariable().getName() = "a"
select operand, "Operand of unary minus expression"
