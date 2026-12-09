/**
 * @id java_metaop_085
 * @kind problem
 * @problem.severity warning
 */
import java

from Callable c, Exception e
where e.getCallable() = c and e.getName() = "IOException"
select c, "Callable declares IOException in its throws clause."
