/**
 * @name Local variable annotated with Mark
 * @description Finds local variable declarations carrying the Mark annotation.
 * @kind problem
 * @id java_metaop_171
 */
import java

from LocalVariableDecl d, Annotation a, AnnotationType t
where
  a = d.getADeclaredAnnotation() and
  t = a.getType() and
  t.getName() = "Mark"
select d, "Local variable is annotated with Mark."
