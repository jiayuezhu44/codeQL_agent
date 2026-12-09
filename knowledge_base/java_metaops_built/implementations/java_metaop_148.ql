/**
 * @name Get type of local variable
 * @description Reports local variables declared with primitive type int.
 * @kind problem
 * @id java_metaop_148
 */

import java

from LocalVariableDecl d, TypeAccess t
where
  d.getType() = t.getType() and
  t.getType().hasName("int")
select t, "Local variable has declared type int."
