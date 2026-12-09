/**
 * @name Byte formal parameter
 * @description Finds formal parameters declared with primitive byte type.
 * @kind problem
 * @id java_metaop_053
 */
import java

from Parameter p, PrimitiveType t
where p.getType() = t and t.getName() = "byte"
select p, "Formal parameter has primitive byte type."
