/**
 * @name Variable access is being written
 * @description Reports variable accesses that are destinations of assignments.
 * @kind problem
 * @id java/variable-access-being-written
 * @problem.severity warning
 */

import java

from VarAccess access
where access.isVarWrite()
select access, "This variable access is being written."
