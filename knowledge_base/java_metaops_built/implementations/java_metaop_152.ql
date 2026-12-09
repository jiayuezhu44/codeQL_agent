/**
 * @name Local byte variable
 * @description Checks whether a local variable is declared with primitive byte type.
 * @kind problem
 * @id java_metaop_152
 */
import java

from LocalVariableDecl v, PrimitiveType t
where v.getType() = t and t.hasName("byte")
select v, "Local variable is declared with type byte."
