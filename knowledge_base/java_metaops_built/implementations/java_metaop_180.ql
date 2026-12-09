/**
 * @name Read of an int variable
 * @description Reports reads of variables declared with primitive int type.
 * @kind problem
 * @id java_metaop_180
 */
import java

from VarRead access, PrimitiveType type
where
  access.getVariable().getType() = type and
  type.hasName("int")
select access, "This variable read refers to an int variable."
