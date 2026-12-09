/**
 * @name Get block body of lambda
 * @description Reports the block body of each lambda expression with a block body.
 * @kind problem
 * @problem.severity recommendation
 * @id java/lambda-block-body
 */

import java

from LambdaExpr lambda, BlockStmt body
where body = lambda.getStmtBody()
select body, "Block body of this lambda."
