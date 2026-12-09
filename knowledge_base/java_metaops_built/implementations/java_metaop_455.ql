/**
 * @name Get initial SSA definition of local variable
 * @description Reports the initializer of a local variable that is subsequently read.
 * @kind problem
 * @id java_metaop_455
 */
import java

from LocalVariableDeclExpr decl, LocalVariableDecl variable, Expr initializer, VarAccess use
where
  decl.getVariable() = variable and
  initializer = variable.getInitializer() and
  use.getVariable() = variable
select initializer, "Initial definition of $@ is read here.", variable, variable.getName()
