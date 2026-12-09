/**
 * @name Float array declarations
 * @description Checks whether an array declaration has primitive float elements.
 * @kind problem
 * @id java_metaop_333
 */
import java

from Field f, Array t, PrimitiveType p
where f.getType() = t and t.getElementType() = p and p.hasName("float")
select f, "Array has primitive float elements."
