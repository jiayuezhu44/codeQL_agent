/**
 * @name Get dominance frontier
 * @kind problem
 * @id java/dominance-frontier
 */

import java

from BasicBlock source, BasicBlock join
where source.inDominanceFrontier(join)
select join, "This block is in a dominance frontier."
