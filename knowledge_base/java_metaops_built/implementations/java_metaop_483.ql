/**
 * @name Get intermediate node on local flow path
 * @description Reports a node between two nodes connected by local data flow in one callable.
 * @kind problem
 * @id java/metaop_483
 * @problem.severity warning
 */

import java
import semmle.code.java.dataflow.DataFlow

from DataFlow::Node source, DataFlow::Node intermediate, DataFlow::Node sink
where
  source != intermediate and
  intermediate != sink and
  source != sink and
  source.getEnclosingCallable() = intermediate.getEnclosingCallable() and
  intermediate.getEnclosingCallable() = sink.getEnclosingCallable() and
  DataFlow::localFlow(source, intermediate) and
  DataFlow::localFlow(intermediate, sink)
select intermediate, "This node is an intermediate node on a local data-flow path."
