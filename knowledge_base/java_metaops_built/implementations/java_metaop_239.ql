/**
 * @name Record-typed argument
 * @description Reports arguments whose static type is a record.
 * @kind problem
 * @id java_metaop_239
 */
import java

from Argument arg, Record record
where arg.getType() = record
select arg, "This argument has record type."
