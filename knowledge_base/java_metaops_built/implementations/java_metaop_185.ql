/**
 * @name Access to a Widget variable
 * @description Reports reads of variables whose static class type is Widget.
 * @kind problem
 * @id java_metaop_185
 */

import java

from VarRead access
where access.getType() instanceof RefType and
  access.getType().(RefType).hasQualifiedName("", "Widget")
select access, "Access to a variable of class type Widget."
