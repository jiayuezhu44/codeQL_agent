/**
 * @name Resolve constructor call
 * @description Resolves a class instance creation expression to its constructor.
 * @kind problem
 * @problem.severity recommendation
 * @id java/resolve-constructor-call
 */
import java

from ClassInstanceExpr creation, Constructor target
where
  target = creation.getConstructor() and
  exists(IntegerLiteral argument | argument = creation.getArgument(_))
select creation, "Resolves to constructor " + target.getName()
