/**
 * @name Get a declared annotation of field
 * @description Finds fields with at least one annotation declared directly on them.
 * @kind problem
 * @id java/metaop-140
 * @problem.severity warning
 */

import java

from Field f
where exists(Annotation a | a = f.getAnAssociatedAnnotation())
select f, "Field has a declared annotation."
