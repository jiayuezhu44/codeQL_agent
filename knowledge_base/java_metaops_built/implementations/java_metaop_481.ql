/**
 * @name Get one-step local must-flow
 * @description Reports a local declaration whose value is directly given by another local value in the same callable.
 * @kind problem
 * @id java/metaop/481
 * @severity warning
 */

import java

from LocalVariableDeclExpr destination, VarAccess source
where
  source = destination.getInit() and
  source.getEnclosingCallable() = destination.getEnclosingCallable()
select destination, "Local value flows directly into this declaration."
