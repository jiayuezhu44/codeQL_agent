/**
 * @name Write that replaces a previous variable definition
 * @description Reports a write to a local variable when a subsequent read in the same callable can observe it.
 * @kind problem
 * @id java/metaop-459
 * @problem.severity warning
 */
import java

from VarWrite write, VarAccess read
where
  write.isLocal() and
  read.isVarRead() and
  write.getVariable() = read.getVariable() and
  write.getEnclosingCallable() = read.getEnclosingCallable() and
  write.getLocation().getStartLine() <= read.getLocation().getStartLine()
select write, "This write replaces an earlier definition before the variable is read."
