/**
 * @name Local variable initialized to a literal
 * @description Reports the literal expression used to initialize the target local variable.
 * @kind problem
 * @problem.severity warning
 * @id java/metaop_168
 */
import java

from LocalVariableDecl v, Expr init
where
  v.getName() = "target" and
  init = v.getInitializer() and
  init instanceof Literal
select init, "Local variable is initialized to this literal value."
