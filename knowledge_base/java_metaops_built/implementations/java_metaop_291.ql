/**
 * @name Lambda expression with expression body
 * @description Checks whether a lambda expression has an expression body.
 * @kind problem
 * @id java_metaop_291
 */

import java

from LambdaExpr lambda
where lambda.hasExprBody()
select lambda, "Lambda expression has an expression body."
