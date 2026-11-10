import python
import semmle.python.types.FunctionObject

from Function callee, FunctionObject fo, CallNode callNode
where fo.getFunction() = callee and
  callNode = fo.getACall() and callee.getName() = "target"
select callNode, callee, "Call resolves to this specified function."
