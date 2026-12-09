/**
 * @name Get catch clause parameter
 * @description Selects the parameter named e declared by a catch clause.
 * @kind problem
 * @id java_metaop_265
 * @severity recommendation
 */
import java

from CatchClause c
where c.getVariable().getName() = "e"
select c.getVariable(), "Catch clause parameter"
