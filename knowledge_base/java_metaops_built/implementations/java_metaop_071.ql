/**
 * @name Methods returning String
 * @description Finds methods whose declared return type is String.
 * @kind problem
 * @id java_metaop_071
 */

import java

from Method m, RefType t
where
  t = m.getReturnType() and
  t.hasQualifiedName("java.lang", "String")
select m, "This method returns String."
