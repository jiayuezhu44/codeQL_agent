/**
 * @name String-valued method call argument
 * @description Reports method-call arguments whose expression type is java.lang.String.
 * @kind problem
 * @id java_metaop_226
 */
import java

from Argument arg
where arg.getType() instanceof Class and arg.getType().hasName("String")
select arg, "This method-call argument has type String."
