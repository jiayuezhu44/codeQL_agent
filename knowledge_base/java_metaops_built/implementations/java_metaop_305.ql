/**
 * @name Record has Javadoc
 * @description Gets the Javadoc comment of a record.
 * @kind problem
 * @id java/record-javadoc
 */
import java

from Record record
where record.getDoc().getJavadoc() instanceof Javadoc
select record, "Record has a Javadoc comment."
