/**
 * @name Methods returning an enum type
 * @description Detects methods whose declared return type is an enum.
 * @kind problem
 * @id java/enum-return-type
 * @problem.severity warning
 */

import java

from Method m, EnumType e
where m.getReturnType() = e
select m, "This method returns an enum type."
