/**
 * @name Methods with declared annotations
 * @description Reports methods that have at least one annotation declared directly on the method.
 * @kind problem
 * @id java_metaop_087
 */

import java

from Method method, Annotation annotation
where method.getADeclaredAnnotation() = annotation
select method, "Method has a declared annotation."

