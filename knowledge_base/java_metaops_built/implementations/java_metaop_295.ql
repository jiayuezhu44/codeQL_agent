/**
 * @name Lambda formal parameter
 * @description Gets the name of the first formal parameter of a lambda expression.
 * @kind problem
 * @id java_metaop_295
 * @problem.severity warning
 */
import java

from LambdaExpr lambda, Parameter p
where p = lambda.asMethod().getParameter(0)
select p, p.getName()
