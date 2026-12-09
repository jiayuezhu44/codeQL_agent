/**
 * @name Enum with a declared annotation
 * @description Finds enum declarations with at least one directly declared annotation.
 * @kind problem
 * @problem.severity warning
 * @id java/enum-declared-annotation
 */

import java

from EnumType e
where e.hasDeclaredAnnotation()
select e, "Enum has a declared annotation."
