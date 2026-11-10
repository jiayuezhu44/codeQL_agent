import python
import semmle.python.types.ClassObject

from Call call, CallNode callNode, ClassObject cls
where
  // MAIN/C1: the call resolves to a Python class object.
  callNode = cls.getACall() and
  call = callNode.getNode()
select call, cls, "Call resolves to a class constructor."
