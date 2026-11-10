import python

/** Find AST nodes whose concrete type is the requested AST type. */
from AstNode node
where node instanceof <TARGET_AST_TYPE>
select node, "Node has the requested AST type"
