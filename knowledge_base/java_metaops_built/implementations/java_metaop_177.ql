/**
 * @name Read of a char variable
 * @description Detects reads of variables declared with primitive char type.
 * @kind problem
 * @id java/metaop-177
 * @problem.severity warning
 */

import java

from VarRead access
where access.getVariable().getType().getName() = "char"
select access, "Read of a char variable."
