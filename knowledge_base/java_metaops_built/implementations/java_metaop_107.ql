/**
 * @name Native method declaration
 * @description Reports methods declared with the native modifier.
 * @kind problem
 * @id java_metaop_107
 */

import java

from Method method
where method.isNative()
select method, "This method is native."
