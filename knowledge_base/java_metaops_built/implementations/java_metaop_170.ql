/**
 * @name Get a declared annotation of local variable
 * @description Finds local variable declarations with at least one directly declared annotation.
 * @kind problem
 * @id java_metaop_170
 */

import java

from LocalVariableDecl v
where exists(v.getADeclaredAnnotation())
select v, "Local variable has a declared annotation."
