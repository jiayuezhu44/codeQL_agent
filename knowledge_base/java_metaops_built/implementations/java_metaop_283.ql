/**
 * @name Get operand type before cast
 * @description Gets cast expressions whose operand has static type java.lang.Object.
 * @kind problem
 * @id java_metaop_283
 * @problem.severity warning
 */
import java

from CastingExpr cast, RefType t
where cast.getExpr().getType() = t and t.getName() = "Object" and t.getPackage().getName() = "java.lang"
select cast, "Cast operand has type " + t.getName()
