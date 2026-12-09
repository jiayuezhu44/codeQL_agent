/**
 * @name Switch case label is 1
 * @description Finds switch case branches labeled with integer constant 1.
 * @kind problem
 * @id java_metaop_257
 */
import java

from ConstCase c, CompileTimeConstantExpr label
where label = c.getValue() and label.getIntValue() = 1
select c, "Switch case label is 1."
