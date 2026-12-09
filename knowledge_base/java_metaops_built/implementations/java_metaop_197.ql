/**
 * @name Read of a transient field
 * @description Identifies reads of instance fields declared transient.
 * @kind problem
 * @id java_metaop_197
 */

import java

from FieldRead read
where read.getField().isTransient()
select read, "Read of a transient field."

