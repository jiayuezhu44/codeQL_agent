/**
 * @name Formal parameter has type int
 * @description Identifies formal parameters declared with primitive type int.
 * @kind problem
 * @id java_metaop_055
 */
import java

from Parameter p, PrimitiveType t
where p.getType() = t and t.hasName("int")
select p, "Formal parameter has primitive type int."
