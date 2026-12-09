/**
 * @id java_metaop_110
 * @kind problem
 * @problem.severity warning
 */
import java

from Method child, Method original
where child.overrides(original)
select child, "Overrides " + original.getName()
