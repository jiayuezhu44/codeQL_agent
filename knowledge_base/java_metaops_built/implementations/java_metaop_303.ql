/**
 * @name Annotation declarations with members
 * @description Identifies annotation element declarations in annotation types that declare members.
 * @kind problem
 * @id java_metaop_303
 */

import java

from AnnotationElement element
select element, "Annotation type member value"

