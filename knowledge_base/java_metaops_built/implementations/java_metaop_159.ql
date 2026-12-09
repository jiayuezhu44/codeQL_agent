/**
 * @name Local variable declared as Widget
 * @description Identifies local variables whose declared class type is Widget.
 * @kind problem
 * @id java_metaop_159
 */

import java

from LocalVariableDecl v
where
  v.getType().(RefType).hasQualifiedName("", "Widget")
select v, "Local variable is declared with type Widget."
