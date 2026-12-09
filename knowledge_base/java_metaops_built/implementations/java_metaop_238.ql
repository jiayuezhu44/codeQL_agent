/**
 * @name Enum-typed argument
 * @description Finds call arguments whose expression type is an enum.
 * @kind problem
 * @problem.severity warning
 * @id java/metaop-238
 */

import java

from Argument arg, EnumType enumType
where arg.getType() = enumType
select arg, "This argument has enum type."

