/**
 * @name Get condition of ternary expression
 * @description Reports the reference to a in the condition of a ternary expression.
 * @kind problem
 * @id java/metaop-286
 * @problem.severity recommendation
 */
import java

from ConditionalExpr ternary, VarRead condition
where condition = ternary.getCondition() and condition.getVariable().getName() = "a"
select condition, "Ternary condition reference a"
