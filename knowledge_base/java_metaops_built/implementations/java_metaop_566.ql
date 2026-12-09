/**
 * @name Read of a volatile field
 * @description Checks for reads of fields declared volatile.
 * @kind problem
 * @id java/volatile-field-read
 * @problem.severity warning
 */

import java

from FieldRead read
where read.getField().isVolatile()
select read, "Read of volatile field."
