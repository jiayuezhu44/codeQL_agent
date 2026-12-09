/**
 * @name Methods returning boolean
 * @description Finds methods whose declared return type is primitive boolean.
 * @kind problem
 * @id java/metaop-072
 * @severity recommendation
 */
import java

from Callable c, PrimitiveType t
where
  t = c.getReturnType() and
  t.hasName("boolean")
select c, "This method returns boolean."
