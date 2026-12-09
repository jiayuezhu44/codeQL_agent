/**
 * @name Methods returning void
 * @description Identifies methods whose declared return type is void.
 * @kind problem
 * @id java_metaop_070
 */
import java

from Method m
where m.getReturnType() instanceof VoidType
select m, "This method returns void."
