/**
 * @name 检查变量是否在使用前已赋值
 * @description 检查变量的每次使用是否都被同一变量之前的赋值严格支配。
 */

import python

from Variable v, NameNode use
where
  use = v.getAUse() and
  forall(NameNode otherUse |
    otherUse = v.getAUse()
  |
    exists(Name store, ControlFlowNode storeNode |
      store = v.getAStore() and
      storeNode.getNode() = store and
      storeNode.strictlyDominates(otherUse)
    )
  )
select v, use, "Variable use is dominated by an earlier assignment/store."
