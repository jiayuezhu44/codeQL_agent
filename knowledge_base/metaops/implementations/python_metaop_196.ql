import python
import semmle.python.Exprs
import semmle.python.Keywords

from Call call, Keyword keyword

where
  keyword = call.getAKeyword() and
  keyword.getArg() = "timeout"

select call, "Call has a timeout keyword argument"
