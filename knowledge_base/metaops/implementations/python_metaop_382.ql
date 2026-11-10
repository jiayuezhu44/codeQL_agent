import python

from AstNode child, AstNode parent
where parent = child.getParentNode()
select child, parent, "Direct AST parent of this node."
