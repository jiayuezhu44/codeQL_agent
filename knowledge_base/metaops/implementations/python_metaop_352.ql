import python

from With w, Expr op
where
  (op = w.getASubExpression() or
   exists(Stmt s | s = w.getASubStatement() and op = s.getASubExpression())) and
  (op instanceof Call or op instanceof Attribute)
select w, op,
  op.toString(),
  "Resource operation inside with; add the specific resource-call constraint."
