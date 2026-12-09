/**
 * @name Get a declared annotation of class
 * @description Finds classes with at least one directly declared annotation.
 * @kind problem
 * @problem.severity recommendation
 * @id java/declared-class-annotation
 */

import java

from Class c
where exists(c.getAnAnnotation())
select c, "This class has a declared annotation."
