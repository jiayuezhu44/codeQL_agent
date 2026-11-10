import python
import semmle.python.types.FunctionObject

from Function caller, Function callee,
     FunctionObject callerObj, FunctionObject calleeObj
where callerObj.getFunction() = caller
  and calleeObj = callerObj.getACallee()
  and calleeObj.getFunction() = callee
  and callee.getName() = "target"
select caller, callee
