import python
import semmle.python.types.FunctionObject

from Function callee, FunctionObject fo, CallNode callNode
where fo.getFunction() = callee and
  callNode = fo.getACall()
select callNode, callee, "Call resolves to this function definition."
