/**
 * @name Local variable declared as String
 * @description Reports local variable declarations whose declared type is String.
 * @kind problem
 * @id java/local-variable-string
 * @problem.severity warning
 */
import java

from LocalVariableDecl v
where v.getType().hasName("String")
select v, "Local variable is declared as String."
