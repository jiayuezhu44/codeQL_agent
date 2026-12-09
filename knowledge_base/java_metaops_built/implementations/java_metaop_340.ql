/**
 * @id java_metaop_340
 * @kind problem
 * @problem.severity warning
 * @title Empty string literal initializes a field
 */
import java

from StringLiteral lit, Field f
where lit.getValue() = "" and f.getInitializer() = lit
select lit, "Empty string literal initializes a field."
