/**
 * @name Detect int literals
 * @description Reports Java integer literals that are not long literals.
 * @kind problem
 * @id java/int-literal-detection
 * @problem.severity warning
 */
import java

from IntegerLiteral literal
select literal, "This is an int literal."

