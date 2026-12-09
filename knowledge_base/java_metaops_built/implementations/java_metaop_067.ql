/**
 * @name Get a usage of a formal parameter
 * @description Finds a variable access that reads a formal parameter.
 * @kind problem
 * @problem.severity recommendation
 * @id java/parameter-usage
 */

import java

from Parameter p, VarAccess access
where access.getVariable() = p
select access, "Formal parameter $@ is used here.", p, p.getName()
