/**
 * @name Long array declaration
 * @description Checks whether an array declaration has primitive long component type.
 * @kind problem
 * @id java_metaop_332
 */

import java

from FieldDeclaration f, ArrayTypeAccess a, TypeAccess t
where
  f.getTypeAccess() = a and
  a.getComponentName() = t and
  t.getType().hasName("long")
select f, "Array component type is long."

