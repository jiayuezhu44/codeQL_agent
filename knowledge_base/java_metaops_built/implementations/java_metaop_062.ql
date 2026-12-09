/**
 * @name Enum-typed formal parameter
 * @description Reports formal parameters whose declared type is an enum.
 * @kind problem
 * @problem.severity warning
 * @id java/enum-typed-formal-parameter
 */

import java

from Parameter p, EnumType t
where p.getType() = t
select p, "Formal parameter has enum type."

