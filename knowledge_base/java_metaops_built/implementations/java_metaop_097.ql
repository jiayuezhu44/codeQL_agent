/**
 * @name Get a formal parameter of a constructor
 * @description Finds each formal parameter declared by a constructor.
 * @kind problem
 * @id java_metaop_097
 */

import java

from Parameter p, Constructor c
where p.getCallable() = c
select p, "Formal parameter of a constructor."
