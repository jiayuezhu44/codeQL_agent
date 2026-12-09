/**
 * @name Get implicit-call SSA definition
 * @description Reports calls that may define a field between two reads of that field.
 * @kind problem
 * @problem.severity warning
 * @id codeql/java_metaop_443
 */
import java

predicate fieldRead(FieldRead r, Field f) { r.getField() = f }
predicate fieldWrite(FieldWrite w, Field f) { w.getField() = f }

from VirtualMethodCall call, Field f, FieldRead first, FieldRead second,
     Method target, FieldWrite write
where
  fieldRead(first, f) and fieldRead(second, f) and
  first.getEnclosingCallable() = call.getEnclosingCallable() and
  second.getEnclosingCallable() = call.getEnclosingCallable() and
  first.getLocation().getStartLine() = call.getLocation().getStartLine() and
  call.getLocation().getStartLine() = second.getLocation().getStartLine() and
  first.getLocation().getStartColumn() < call.getLocation().getStartColumn() and
  call.getLocation().getStartColumn() < second.getLocation().getStartColumn() and
  call.getMethod() = target and
  fieldWrite(write, f) and write.getEnclosingCallable() = target
select call, "This call may define field $@ before its later read.", f, f.getName()

