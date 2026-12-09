/**
 * @name Collection value passed to sink
 * @description Detects a parameter added to a collection, retrieved, and passed to a sink.
 * @kind problem
 * @id java_metaop_500
 */
import java

from MethodCall add, MethodCall get, MethodCall sink, Parameter p
where
  add.getMethod().hasName("add") and
  add.getNumArgument() = 1 and
  get.getMethod().hasName("get") and
  get.getNumArgument() = 1 and
  add.getQualifier().toString() = get.getQualifier().toString() and
  add.getArgument(0) = p.getAnAccess() and
  sink.getMethod().hasName("sink") and
  sink.getNumArgument() = 1 and
  sink.getArgument(0) = get
select sink, "Parameter value stored in a collection is retrieved and passed to this sink."
