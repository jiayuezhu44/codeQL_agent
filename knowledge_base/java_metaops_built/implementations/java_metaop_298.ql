/**
 * @name Annotation declaration has Javadoc
 * @description Gets the Javadoc comment of an annotation declaration.
 * @kind problem
 * @id java/annotation-declaration-javadoc
 * @problem.severity recommendation
 * @precision high
 * @tags maintainability
 */
import java

from AnnotationType a, Javadoc j
where j.getCommentedElement() = a
select a, "Annotation declaration has Javadoc."
