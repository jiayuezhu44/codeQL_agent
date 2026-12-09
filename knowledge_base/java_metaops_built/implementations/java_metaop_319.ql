/**
 * @name Get enum constant A
 * @description Finds the declaration of the enum constant named A.
 * @kind problem
 * @problem.severity recommendation
 * @id java/enum-constant-a
 */

import java

from EnumConstant c
where c.getName() = "A"
select c, "Enum constant A is declared here."
