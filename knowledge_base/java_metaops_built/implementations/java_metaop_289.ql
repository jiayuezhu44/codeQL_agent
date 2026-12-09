/**
 * @name Lambda expression with one parameter
 * @description Reports lambda expressions that have exactly one formal parameter.
 * @kind problem
 * @id java_metaop_289
 */
import java

from LambdaExpr lambda
where lambda.asMethod().getNumberOfParameters() = 1
select lambda, "Lambda expression has exactly one formal parameter."
