/**
 * @name Java float literal
 * @description Identifies numeric literals whose literal form denotes a float.
 * @kind problem
 * @problem.severity warning
 * @id java/float-literal
 */
import java

from FloatLiteral literal
select literal, "This is a float literal."
