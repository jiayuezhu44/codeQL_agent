/**
 * @name Check immediate dominance
 * @description Reports when the block containing an if condition on parameter c immediately dominates a join declaration.
 * @kind problem
 * @id java_metaop_423
 */
import java

from IfStmt branch, LocalVariableDeclExpr joinDecl, Parameter parameter, VarRead conditionRead, BasicBlock conditionBlock, BasicBlock joinBlock
where
  parameter.getName() = "c" and
  conditionRead.getVariable() = parameter and
  conditionRead.getParent*() = branch.getCondition() and
  branch.getCondition().getBasicBlock() = conditionBlock and
  joinDecl.getName() = "join" and
  joinDecl.getBasicBlock() = joinBlock and
  conditionBlock.getEnclosingCallable() = joinBlock.getEnclosingCallable() and
  conditionBlock.immediatelyDominates(joinBlock)
select joinDecl, "The block containing this condition immediately dominates this block."
