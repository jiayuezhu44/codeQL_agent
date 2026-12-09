/**
 * @name Runnable execution entry
 * @description Identifies implementations of Runnable.run.
 * @kind problem
 * @id java/runnable-execution-entry
 * @problem.severity recommendation
 */
import java

from Method m, RefType runnable
where
  runnable.hasQualifiedName("java.lang", "Runnable") and
  m.getName() = "run" and
  m.getDeclaringType().getAnAncestor() = runnable and
  exists(Method overridden |
    overridden = m.getAnOverride() and
    overridden.getDeclaringType() = runnable and
    overridden.getName() = "run"
  )
select m, "This method is a Runnable execution entry."
