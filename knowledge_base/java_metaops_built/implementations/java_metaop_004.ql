/**
 * @name Class has x annotation
 * @description Finds classes annotated with x.
 * @kind problem
 * @id java/metaop_004
 * @problem.severity warning
 */
import java

from Class c
where exists(Annotation a | a = c.getAnAnnotation())
select c, "Class has x annotation."

