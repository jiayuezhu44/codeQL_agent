/**
 * @name Get the left operand of an addition referencing parameter a
 * @description Reports the left operand of an addition when it references parameter a.
 * @kind problem
 * @id java_metaop_278
 */
import java

from AddExpr add, VarAccess left, Parameter a
where
  left = add.getLeftOperand() and
  left.getVariable() = a and
  a.getName() = "a"
select left, "This is the left operand referencing parameter a."
