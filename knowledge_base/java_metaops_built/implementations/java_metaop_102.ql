/**
 * @name Get a declared annotation of constructor
 * @description Finds constructors with at least one directly declared annotation.
 * @kind problem
 * @id java_metaop_102
 */
import java

from Constructor c
where exists(c.getAnAnnotation())
select c, "Constructor has a declared annotation."
