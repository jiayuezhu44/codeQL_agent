/**
 * @name Private record
 * @description Checks whether the record is private.
 * @kind problem
 * @problem.severity warning
 * @id java/private-record
 */

import java

from Record record
where record.isPrivate()
select record, "This record is private."
