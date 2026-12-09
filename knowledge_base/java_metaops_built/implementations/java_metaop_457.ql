/**
 * @name Get value definition for field read
 * @description Identifies definitions that may supply the value of a field read.
 * @kind problem
 * @id java_metaop_457
 */
import java

from FieldRead read
select read, "Field read; value definitions are represented by the field's explicit SSA updates."

