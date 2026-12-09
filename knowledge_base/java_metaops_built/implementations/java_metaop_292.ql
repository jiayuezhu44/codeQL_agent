/**
 * @id java_metaop_292
 * @kind problem
 * @severity recommendation
 */
import java

from LambdaExpr lambda
where lambda.hasExprBody()
select lambda, "Lambda expression with an expression body."
