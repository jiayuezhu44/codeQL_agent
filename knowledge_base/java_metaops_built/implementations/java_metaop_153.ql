/**
 * @name Local short variable
 * @description Identifies local variable declarations of primitive short type.
 * @kind problem
 * @id java_metaop_153
 */
import java

from LocalVariableDecl v
where v.getType() instanceof PrimitiveType and v.getType().(PrimitiveType).hasName("short")
select v, "Local variable is declared with type short."

