/**
 * @name String literal length is three
 * @description Finds string literals whose decoded value has three characters.
 * @kind problem
 * @id java-metaop-339-string-literal-length
 */
import java

from StringLiteral literal
where literal.getValue().length() = 3
select literal, "This string literal has length 3."
