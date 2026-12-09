/**
 * @name Local variable has boxed type
 * @description Checks whether a local variable is declared with a boxed type.
 * @kind problem
 * @id java/local-variable-boxed-type
 * @problem.severity warning
 * @precision high
 * @tags correctness
 */
import java

from LocalVariableDecl v, RefType t
where
  t = v.getType() and
  t instanceof BoxedType
select v, "Local variable has boxed type."
