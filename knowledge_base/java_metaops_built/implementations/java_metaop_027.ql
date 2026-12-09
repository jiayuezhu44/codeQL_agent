/**
 * @name Public interface declaration
 * @description Checks whether an interface declaration is public.
 * @kind problem
 * @id java/public-interface-declaration
 * @problem.severity warning
 */

import java

from Interface i
where i.isPublic()
select i, "This interface is public."
