/**
 * @name Argument has primitive int type
 * @description Reports argument expressions whose type is primitive int.
 * @kind problem
 * @id java_metaop_231
 */

import java

from Argument argument
where argument.getType() instanceof PrimitiveType and
  argument.getType().(PrimitiveType).getName() = "int"
select argument, "This argument has primitive int type."
