/**
 * @name Lambda expressions with String parameters
 * @description Identifies a formal parameter of a lambda expression whose type is java.lang.String.
 * @kind problem
 * @id java_metaop_296
 */
import java

from LambdaExpr lambda, Parameter p, RefType t
where
  p.getCallable() = lambda.asMethod() and
  t = p.getType() and
  t.hasQualifiedName("java.lang", "String")
select p, "Lambda parameter has type java.lang.String."
