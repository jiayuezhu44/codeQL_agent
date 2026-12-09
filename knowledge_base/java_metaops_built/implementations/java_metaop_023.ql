/**
 * @name Interface with declared annotation
 * @description Reports interfaces that have at least one directly declared annotation.
 * @kind problem
 * @id java/metaop/023
 * @problem.severity warning
 */

import java

from Interface i
where exists(i.getADeclaredAnnotation())
select i, "Interface has a declared annotation."
