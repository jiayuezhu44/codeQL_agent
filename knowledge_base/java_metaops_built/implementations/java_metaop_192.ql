/**
 * @name Access target is a field
 * @description Identifies accesses to the field named target.
 * @kind problem
 * @problem.severity warning
 * @id java/metaop-192
 */

import java

from FieldWrite access
select access, "This expression writes a field."
