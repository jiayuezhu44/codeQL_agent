/**
 * @name Return of an int field
 * @description Finds returns of field accesses that refer to int fields.
 * @kind problem
 * @id java/metaop-174
 * @problem.severity warning
 */
import java

from ReturnStmt ret, FieldRead access, Field f
where
  ret.getExpr() = access and
  access.getField() = f and
  f.getType() instanceof PrimitiveType and
  f.getType().(PrimitiveType).hasName("int")
select access, "Returned field access refers to an int field."
