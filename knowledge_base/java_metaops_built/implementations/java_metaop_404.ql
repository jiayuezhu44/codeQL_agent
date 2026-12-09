/**
 * @name CFG back edge from loop body to loop head
 * @description Identifies control-flow edges that return to a dominating loop head.
 * @kind problem
 * @id codeql/java/metaop-404
 * @problem.severity warning
 */
import java

from ControlFlowNode source, ControlFlowNode target
where source.getASuccessor() = target and target.dominates(source)
select source, "This control-flow edge returns to a loop head."
