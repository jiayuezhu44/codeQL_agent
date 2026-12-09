/**
 * @name Local variables with declared annotations
 * @description Finds local variable declarations with at least one declared annotation.
 * @kind problem
 * @id java_metaop_169
 */
import java

from LocalVariableDecl v
where v.hasDeclaredAnnotation()
select v, "Local variable has a declared annotation."
