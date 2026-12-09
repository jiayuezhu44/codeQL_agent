/**
 * @name Enum-typed field
 * @description Identifies fields whose declared type is an enum.
 * @kind problem
 * @problem.severity recommendation
 * @id java/metaop-137
 */
import java

from Field f
where f.getType() instanceof EnumType and not f instanceof EnumConstant
select f, "This field has an enum type."
