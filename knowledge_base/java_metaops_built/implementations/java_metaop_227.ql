/**
 * @name Boolean arguments
 * @description Reports arguments whose expression has boolean type.
 * @kind problem
 * @id java_metaop_227
 */

import java

from Argument arg
where arg.getType() instanceof BooleanType
select arg, "This argument has boolean type."
