/**
 * @name Java long literal
 * @description Checks whether a numeric literal is written as a long literal.
 * @kind problem
 * @id java_metaop_345
 */
import java

from LongLiteral literal
select literal, "Long literal"
