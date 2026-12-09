/**
 * @name Package-private annotation type
 * @description Finds annotation type declarations with package-level visibility.
 * @id java/package-private-annotation-type
 * @kind problem
 * @problem.severity recommendation
 */
import java

from AnnotationType a
where not a.isPublic() and not a.isProtected() and not a.isPrivate()
select a, "Annotation type declaration is package private."
