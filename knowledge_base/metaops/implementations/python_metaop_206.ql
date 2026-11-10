import python
import semmle.python.types.FunctionObject
from Function f, FunctionObject fo
where fo.getFunction() = f and fo.getACallee() = fo
select f, "Function directly calls itself."
