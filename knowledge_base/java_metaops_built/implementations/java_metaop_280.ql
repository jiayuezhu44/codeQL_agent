/**
 * @name Get the operator of an infix expression
 * @description Finds Java addition expressions.
 * @kind problem
 * @id java/metaop/280
 * @problem.severity recommendation
 */

import java

from AddExpr expr
select expr, "Addition operator"
