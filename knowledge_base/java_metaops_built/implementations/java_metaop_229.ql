/**
 * @name Byte-typed call argument
 * @description Reports call arguments whose expression type is primitive byte.
 * @kind problem
 * @id java_metaop_229
 */

import java

from Argument arg, PrimitiveType t
where
  t = arg.getType() and
  t.getName() = "byte"
select arg, "This argument has primitive byte type."
