/**
 * @name Interface has declared annotations
 * @description Check whether an interface has one or more annotations declared directly on it.
 * @kind problem
 * @id java/metaop_022
 * @problem.severity warning
 */

import java

from Interface i, DeclAnnotation a
where a.getParent() = i
select i, "This interface has a declared annotation."
