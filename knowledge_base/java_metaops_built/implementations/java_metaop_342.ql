/**
 * @name Boolean literal is true
 * @description Identifies boolean literals whose value is true.
 * @kind problem
 * @id java_metaop_342
 */
import java

from BooleanLiteral literal
where literal.getBooleanValue() = true
select literal, "Boolean literal is true."
