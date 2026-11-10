import python
import semmle.python.types.FunctionObject

from Function callee, FunctionObject fo, CallNode callNode
where fo.getFunction() = callee and
  callNode = fo.getACall() and callee.isMethod()
select callNode, callee, "Call resolves to this method definition."
