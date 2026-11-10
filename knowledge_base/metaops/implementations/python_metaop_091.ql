import python

from Function f, LocalVariable v
where
  // MAIN: Variable.getScope() returns Scope, narrowed here to Function.
  v.getScope() = f and
  // C1: exclude local variables that represent function parameters.
  not v.isParameter()
select f, v
