/**
 * @name Locally propagated field value
 * @description Detects a field value written and read within the same callable.
 * @kind problem
 * @id java_metaop_477
 */

import java
import semmle.code.java.dataflow.DataFlow

from FieldWrite write, FieldRead read, Callable callable, Expr source
where
  write.getEnclosingCallable() = callable and
  read.getEnclosingCallable() = callable and
  write.getField() = read.getField() and
  source = write.getASource() and
  DataFlow::localExprFlow(source, read)
select read, "Field value written here is locally propagated to this read."

