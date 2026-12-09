/**
 * @name Access to a public field
 * @description Reports access to a field declared public.
 * @kind problem
 * @problem.severity recommendation
 * @id java/metaop-200
 */

import java

from FieldAccess access
where access.getField().isPublic()
select access.getField(), "Access to public field"
