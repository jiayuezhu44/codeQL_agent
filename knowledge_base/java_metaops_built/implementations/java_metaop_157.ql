/**
 * @name Local variable declared as double
 * @description Checks whether a local variable is declared with primitive double type.
 * @kind problem
 * @id java_metaop_157
 */
import java

from LocalVariableDecl v
where v.getType() instanceof PrimitiveType and v.getType().getName() = "double"
select v, "Local variable is declared as double."
