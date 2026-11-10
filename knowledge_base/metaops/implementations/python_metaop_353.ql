import python

from With w, With additionalManager, Expr firstContext, Expr additionalContext
where
  firstContext = w.getContextExpr() and
  // C1: comma-separated managers are extracted as same-line nested With nodes.
  additionalManager = w.getAStmt() and
  additionalManager.getLocation().getStartLine() = w.getLocation().getStartLine() and
  additionalContext = additionalManager.getContextExpr()
select w, "With statement contains multiple context managers."
