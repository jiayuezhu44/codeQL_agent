/**
 * @name Volatile field
 * @description Identifies fields declared with the volatile modifier.
 * @kind problem
 * @problem.severity recommendation
 * @id java/volatile-field
 */
import java

from Field f
where f.isVolatile()
select f, "This field is volatile."

