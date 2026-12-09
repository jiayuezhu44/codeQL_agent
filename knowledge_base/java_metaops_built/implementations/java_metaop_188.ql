/**
 * @name Access to a record-typed variable
 * @description Reports variable reads whose declared type is a record.
 * @kind problem
 * @id java/record-variable-access
 * @problem.severity warning
 */

import java

from VarRead access, Record record
where access.getVariable().getType() = record
select access, "This variable access reads a record-typed variable."

