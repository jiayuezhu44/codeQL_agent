/**
 * @name Local variable has enum type
 * @description Identifies local variable declarations whose declared type is an enum.
 * @kind problem
 * @id java_metaop_161
 */
import java

from LocalVariableDecl v
where v.getType() instanceof EnumType
select v, "Local variable is declared with an enum type."
