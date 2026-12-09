/**
 * @name Argument has target class type
 * @description Checks whether an invocation argument has class type Widget.
 * @kind problem
 * @problem.severity warning
 * @id java_metaop_236
 */

import java

from Argument arg, RefType t
where
  arg.getType() = t and
  t.hasQualifiedName("", "Widget")
select arg, "Argument has type Widget."
