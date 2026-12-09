/**
 * @name Get one direct call site of a method
 * @description Select a method invocation expression and its directly enclosing callable.
 * @kind problem
 * @id java_metaop_355
 */
import java

from MethodCall call
select call, "Direct call site"

