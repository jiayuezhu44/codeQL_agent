/**
 * @name Nodes in the same callable
 * @description Checks whether two flow nodes belong to the same callable CFG.
 * @kind problem
 * @problem.severity warning
 * @id java/nodes-same-callable-cfg
 */
import java

from IntegerLiteral x, IntegerLiteral y, Callable c
where
  x.toString() = "1" and
  y.toString() = "2" and
  x.getEnclosingCallable() = c and
  y.getEnclosingCallable() = c
select x, "Node 1 and node 2 belong to the same callable CFG."
