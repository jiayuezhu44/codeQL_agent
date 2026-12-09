/**
 * @name Private annotation declaration
 * @description Finds annotation type declarations with an explicit private modifier.
 * @kind problem
 * @id java_metaop_301
 */

import java

from AnnotationType annotation
where annotation.hasModifier("private")
select annotation, "Annotation declaration is private."

