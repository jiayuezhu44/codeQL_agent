/**
 * @id java_metaop_111
 * @kind problem
 * @problem.severity warning
 */
import java

from Method m, RefType t
where
  t = m.getDeclaringType() and
  t.getName() = "A"
select m, t.getName()

