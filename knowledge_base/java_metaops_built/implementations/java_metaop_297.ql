/**
 * @name Annotation declaration name
 * @description Gets the name of an annotation declaration.
 * @kind problem
 * @id java/metaop-297
 * @problem.severity warning
 */

import java

from AnnotationType a
select a, a.getName()
