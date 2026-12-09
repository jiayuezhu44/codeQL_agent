/**
 * @name Callable preserves taint
 * @description Identifies callables whose return value is influenced by a parameter.
 * @kind problem
 * @id java_metaop_534
 */
import java
import semmle.code.java.dataflow.TaintTracking
import semmle.code.java.dataflow.DataFlow

predicate preservesTaint(Callable c) {
  exists(DataFlow::ExplicitParameterNode p, ReturnStmt r |
    p.getParameter().getCallable() = c and
    r.getEnclosingCallable() = c and
    TaintTracking::localTaint(p, DataFlow::exprNode(r.getExpr()))
  )
}

from Callable c
where preservesTaint(c)
select c, "This callable returns a value influenced by one of its parameters."
