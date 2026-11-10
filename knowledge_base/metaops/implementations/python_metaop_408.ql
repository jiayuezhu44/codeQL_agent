import python

from AstNode a, AstNode b
where a != b and
  (
    a.getLocation().getStartLine() < b.getLocation().getStartLine()
    or
    a.getLocation().getStartLine() = b.getLocation().getStartLine() and
    a.getLocation().getStartColumn() < b.getLocation().getStartColumn()
  )
select a, b, "First AST node appears earlier in source order."
