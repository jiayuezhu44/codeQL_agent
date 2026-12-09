/**
 * @name Check whether a method is final
 * @description Identifies method declarations with the final modifier.
 * @kind problem
 * @id java/metaop-106
 * @problem.severity recommendation
 */
import java

from Method m
where m.isFinal()
select m, "This method is final."
