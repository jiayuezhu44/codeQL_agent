import python

from AstNode parent, AstNode child
where child = parent.getAChildNode()
select parent, child, "A direct AST child of this node."
