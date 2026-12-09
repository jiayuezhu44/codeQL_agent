/**
 * @name Local taint flow from args to sink
 * @description Detects a sink argument locally tainted by args[0].
 * @kind problem
 * @id java_metaop_522
 */
import java
import semmle.code.java.dataflow.DataFlow
import semmle.code.java.dataflow.TaintTracking

from ArrayAccess source, MethodCall sink, Expr sinkArg
where
  source.getArray() instanceof VarAccess and
  source.getArray().(VarAccess).getVariable() = source.getEnclosingCallable().getParameter(0) and
  source.getIndex() = 0 and
  sink.getMethod().getName() = "sink" and
  sinkArg = sink.getArgument(0) and
  TaintTracking::localTaint(DataFlow::exprNode(source), DataFlow::exprNode(sinkArg))
select sinkArg, "This sink argument is locally tainted by args[0]."
