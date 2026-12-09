/**
 * @name Read of a final field
 * @description Reports reads of fields declared final.
 * @kind problem
 * @problem.severity warning
 * @id java/metaop-198
 */
import java

from FieldRead read
where read.getField().isFinal()
select read.getField(), "This field is final."
