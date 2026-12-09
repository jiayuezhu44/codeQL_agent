/**
 * @name Get the value of a true boolean literal
 * @description Identifies boolean literal expressions whose value is true.
 * @kind problem
 * @problem.severity recommendation
 * @id java/boolean-literal-true
 */

import java

from BooleanLiteral literal
where literal.getBooleanValue() = true
select literal, "Boolean literal has value true."
