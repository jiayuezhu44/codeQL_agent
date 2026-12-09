/**
 * @name Transient field
 * @description Check whether the field is transient.
 * @kind problem
 * @id java_metaop_123
 */

import java

from Field field
where field.isTransient()
select field.getDeclaration(), "This field is transient."
