/** @name Assignment of 2 in case 1
 * @description Finds assignment of integer literal 2 in a switch branch.
 * @kind problem
 * @id java_metaop_255
 */
import java
from AssignExpr a, IntegerLiteral rhs
where rhs.getValue() = "2" and a.getRhs() = rhs
select rhs, "Integer literal 2 is assigned in a switch branch."
