/**
 * @name Get the type after casting in cast expression
 * @description Identifies cast expressions whose target type is java.lang.String.
 * @kind problem
 * @id java_metaop_284
 */
import java

from CastExpr cast, RefType target
where cast.getTypeExpr().getType() = target and
  target.hasQualifiedName("java.lang", "String")
select cast, "Cast expression has target type java.lang.String."

