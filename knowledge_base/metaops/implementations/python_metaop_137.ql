import python
import semmle.python.essa.Definitions

from SsaSourceVariable v
where v instanceof ClassLocalVariable
  and v.getName() != "__init__"
select v, "Variable is a class-local variable."
