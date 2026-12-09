/**
 * @name Restrict local flow to same callable
 * @description Detects value flow from one local variable definition to another within the same Java callable.
 * @kind problem
 * @problem.severity warning
 * @id java/metaop/484
 */

import java
import semmle.code.java.dataflow.DataFlow

predicate localDefinitionFlow(LocalVariableDeclExpr source, LocalVariableDeclExpr sink) {
  source != sink and
  source.getVariable() != sink.getVariable() and
  DataFlow::localExprFlow(source.getInit(), sink.getInit()) and
  exists(DataFlow::Node sourceNode, DataFlow::Node sinkNode |
    sourceNode = DataFlow::exprNode(source.getInit()) and
    sinkNode = DataFlow::exprNode(sink.getInit()) and
    sourceNode.getEnclosingCallable() = sinkNode.getEnclosingCallable()
  )
}

from LocalVariableDeclExpr source, LocalVariableDeclExpr sink
where localDefinitionFlow(source, sink)
select sink, "Value flow remains within the same callable."
