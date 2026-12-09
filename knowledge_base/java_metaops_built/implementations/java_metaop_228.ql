/**
 * @name Argument has char type
 * @description Checks whether an invocation argument has primitive char type.
 * @kind problem
 * @problem.severity warning
 * @id java/argument-char-type
 */
import java

from Argument arg
where arg.getType().toString() = "char"
select arg, "Argument has primitive char type"
