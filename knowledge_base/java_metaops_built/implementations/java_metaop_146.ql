/**
 * @name Access to a field
 * @description Gets an access to a field.
 * @kind problem
 * @id java/access-to-field
 * @severity recommendation
 * @language java
 */

import java

from FieldRead access
where access.getField() instanceof InstanceField
select access, "Access to field " + access.getField().getName()
