/**
 * @name python_metaop_409
 * @description Generated final CodeQL for MetaOp: 检查一个节点是否支配另一个节点
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_409
 */

import python

import semmle.python.controlflow.BasicBlocks

from BasicBlock a, BasicBlock b
where a.dominates(b)
select a, b, "First basic block dominates the second."
