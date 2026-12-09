/**
 * @name Read of an enum-typed variable
 * @description Identifies reads of variables whose declared type is an enum.
 * @kind problem
 * @id java_metaop_187
 */

import java

from VarRead read, Variable variable, EnumType enumType
where
  read.getVariable() = variable and
  variable.getType() = enumType
select read, "This variable read accesses an enum-typed variable."

