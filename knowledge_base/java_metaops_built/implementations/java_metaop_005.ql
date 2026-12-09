/**
 * @name Get class Javadoc
 * @description Identifies Java class declarations with an associated Javadoc comment.
 * @kind problem
 * @id java_metaop_005
 */

import java

from Class c, Javadoc j
where j.getCommentedElement() = c
select c, "Class has Javadoc"

