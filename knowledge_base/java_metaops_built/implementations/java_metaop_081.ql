/**
 * @name Methods returning Widget
 * @description Finds methods whose declared return type is Widget.
 * @kind problem
 * @id java_metaop_081
 */
import java

from Method m, Class c
where c.getName() = "Widget" and m.getReturnType() = c
select m, "This method returns Widget."
