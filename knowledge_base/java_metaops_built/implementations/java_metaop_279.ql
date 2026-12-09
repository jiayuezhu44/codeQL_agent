/**
 * @name Get the right operand of an integer addition expression
 * @description Reports the variable reference used as the right operand of an integer addition expression when it is named `b`.
 * @kind problem
 * @problem.severity warning
 * @id java/metaop-279
 */

import java

from AddExpr add, VarRead right
where
  add.getType().hasName("int") and
  right = add.getRightOperand() and
  right.getVariable().getName() = "b"
select right, "Right operand of integer addition expression."
