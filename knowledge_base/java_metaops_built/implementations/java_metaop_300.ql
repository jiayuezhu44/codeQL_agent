/**
 * @name Public annotation declaration
 * @description Checks whether an annotation type declaration is public.
 * @kind problem
 * @problem.severity warning
 * @id java/metaop/300
 */
import java

from AnnotationType a
where a.isPublic()
select a, "Annotation declaration is public."
