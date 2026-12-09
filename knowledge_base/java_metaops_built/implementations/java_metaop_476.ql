/**
 * @name Check local flow through array element
 * @description Detect values assigned to an array element and later read to initialize a local variable in the same method.
 * @kind problem
 * @id java_metaop_476
 */
import java
import semmle.code.java.dataflow.DataFlow
module ArrayElementFlowConfig implements DataFlow::ConfigSig {
 predicate isSource(DataFlow::Node source) {
  exists(AssignExpr assignment, ArrayAccess write, Expr rhs |
   assignment.getAChildExpr() = write and assignment.getAChildExpr() = rhs and
   source.asExpr() = rhs
  )
 }
 predicate isSink(DataFlow::Node sink) {
  exists(LocalVariableDeclExpr decl, ArrayAccess read |
   decl.getAChildExpr() = read and sink.asExpr() = read
  )
 }
}
module ArrayElementFlow = DataFlow::Global<ArrayElementFlowConfig>;
from DataFlow::Node source, DataFlow::Node sink, ArrayAccess read
where ArrayElementFlow::flow(source,sink) and sink.asExpr()=read and
 source.getEnclosingCallable()=sink.getEnclosingCallable()
select read, "Array element value flows into this local initializer."
