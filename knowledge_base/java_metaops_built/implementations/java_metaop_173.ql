/**
 * @name Get name of accessed field returned directly
 * @description Reports the name of the field accessed directly in a return expression.
 * @kind problem
 * @id java_metaop_173
 */
import java

from ReturnStmt ret, FieldRead access, Field field
where ret.getExpr() = access and access.getField() = field and field.getName() = "target"
select access, field.getName()
