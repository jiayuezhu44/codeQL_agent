/**
 * @name Check whether a call argument has primitive long type
 * @description Identifies call argument expressions whose static type is primitive long.
 * @kind problem
 * @id java_metaop_232
 */
import java

from Argument arg
where arg.getType() instanceof PrimitiveType and arg.getType().(PrimitiveType).hasName("long")
select arg, "Argument has primitive long type."

