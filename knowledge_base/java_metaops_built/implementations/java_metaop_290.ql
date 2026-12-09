/**
 * @id java_metaop_290
 * @kind problem
 * @problem.severity recommendation
 */
import java

from LambdaExpr lambda, Parameter p
where
  p.getCallable() = lambda.asMethod() and
  not exists(Parameter earlier |
    earlier.getCallable() = lambda.asMethod() and
    earlier.getLocation().getStartColumn() < p.getLocation().getStartColumn()
  )
select p, "First formal parameter of this lambda expression"
