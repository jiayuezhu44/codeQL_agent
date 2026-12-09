/**
 * @name Field annotated with x
 * @description Check whether a field has the x annotation.
 * @kind problem
 * @id java/metaop-141
 * @problem.severity warning
 */

import java

from Field f, Annotation ann
where ann = f.getAnAnnotation() and ann.getType().getName() = "Mark"
select f, "Field has the x annotation."
