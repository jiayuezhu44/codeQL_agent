/**
 * @name Method call qualified by super
 * @description Identifies method calls whose explicit caller is super.
 * @kind problem
 * @problem.severity warning
 * @id java/super-qualified-method-call
 */
import java

from SuperMethodCall call
select call, "Method call is qualified by super."
