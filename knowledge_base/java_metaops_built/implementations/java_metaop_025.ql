/**
 * @id java/metaop-025
 * @kind problem
 * @problem.severity warning
 */
import java

from Interface i, Javadoc j
where j.getCommentedElement() = i
select i, "Interface has Javadoc documentation"
