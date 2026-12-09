/**
 * @name Public enum declaration
 * @description Checks whether an enum declaration is public.
 * @kind problem
 * @id java_metaop_316
 */

import java

from EnumType e
where e.isPublic()
select e, "This enum is public."

