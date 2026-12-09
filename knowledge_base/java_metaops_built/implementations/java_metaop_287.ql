/**
 * @name Ternary true branch is one
 * @description Detects conditional expressions whose true branch is the integer literal 1.
 * @kind problem
 * @problem.severity warning
 * @id java/ternary-true-branch-one
 */

import java

from ConditionalExpr conditional, IntegerLiteral one
where conditional.getBranchExpr(true) = one and one.getValue() = "1"
select one, "The true branch of this conditional expression is the integer literal 1."
