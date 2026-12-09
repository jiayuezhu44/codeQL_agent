/**
 * @name Lambda expression with a block body
 * @description Identifies lambda expressions whose body is a block.
 * @kind problem
 * @id java_metaop_293
 */

import java

from LambdaExpr lambda
where lambda.hasStmtBody()
select lambda, "Lambda expression has a block body."
