/**
 * @name Local variable declared as float
 * @description Reports local variable declarations whose declared type is primitive float.
 * @kind problem
 * @id java_metaop_156
 */
import java

from LocalVariableDecl v
where v.getType() instanceof PrimitiveType and v.getType().(PrimitiveType).getName() = "float"
select v, "Local variable is declared as float."

