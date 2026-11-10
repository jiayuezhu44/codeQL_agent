import python

from Comp comp, If filter, Compare test
where
  filter = comp.getFunction().getStmt(0).(For).getAStmt().(If) and
  test = filter.getASubExpression()
select comp, "Compare"