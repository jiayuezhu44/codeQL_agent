/**
 * @name Get a component of record
 * @description Identifies each component declared by a Java record.
 * @kind problem
 * @id java_metaop_309
 */

import java

from Field component
where component.getDeclaringType() instanceof Record
select component, "Record component"
