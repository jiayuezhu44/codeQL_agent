/**
 * @id java/metaop-047
 * @kind problem
 * @problem.severity recommendation
 * @precision high
 */
import java

from Method m
where m.getNumberOfParameters() = 2
select m, "Method has exactly two formal parameters."
