/**
 * @name Local variable declared as int
 * @description Identifies local variable declarations with primitive int type.
 * @kind problem
 * @id java_metaop_154
 */

import java

from LocalVariableDecl v
where v.getType().(PrimitiveType).hasName("int")
select v, "Local variable is declared as int."
