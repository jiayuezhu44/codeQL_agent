/**
 * @name Catch parameter named e
 * @description Select the declaration of a catch parameter named e.
 * @kind problem
 * @id java_metaop_266
 */
import java

from CatchClause c, LocalVariableDeclExpr v
where c.getVariable() = v and v.getName() = "e"
select v, "Catch parameter name is e."
