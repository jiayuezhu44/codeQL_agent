/**
 * @name Argument-to-parameter flow
 * @description Checks whether a caller parameter is passed to the corresponding callee parameter.
 * @kind problem
 * @id java/argument-to-parameter-flow
 * @problem.severity recommendation
 * @precision high
 * @tags maintainability
 */
import java

from MethodCall call, int i, Expr arg, Parameter param, VarAccess read, Parameter source
where
  arg = call.getArgument(i) and
  param = call.getMethod().getParameter(i) and
  read = arg and
  read.getVariable() = source
select arg, "Argument value flows to this parameter."
